"""The report of a new A2 or A3 review is one designated citation (0.57.0, contract 6.7): the last comma-separated item
of AI-Reviewed-by is a link, or the path of a regular file the change commits. Paths elsewhere are prose, and no path or
link counts as the reviewing model."""
import json

import pytest

from aisignoff.model import Declaration, names_report, validate
from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import GATE, STRICT, proposal

WRITER, OTHER = "Claude Opus 5.5 (Anthropic)", "GPT Sol (OpenAI)"
RANKED = STRICT.replace('"A1"', '"A2"') + ('[[model]]\nname = "Claude Opus"\nvendor = "Anthropic"\ntier = 3\n'
                                           '[[model]]\nname = "GPT Sol"\nvendor = "OpenAI"\ntier = 3\n')


@pytest.fixture(params=["unranked", "ranked"])
def r(request, tmp_path, monkeypatch):
    gate = RANKED if request.param == "ranked" else STRICT.replace('"A1"', '"A2"')
    r = proposal(tmp_path, monkeypatch, **{GATE: gate})
    r.write("src/solver.py", ["edited"])
    r.write("reviews/new.md", ["the report"])
    r.commit("edit")
    return r


def judge(r, reviewer, level="A2"):
    """The verdicts of check-pr and of the binding lint on one new record, which agree."""
    blob = r.g("rev-parse", "HEAD:src/solver.py")
    r.write("reviews/new.toml", ["[[attestations]]", 'commit = "self"', 'path = "src/solver.py"', f'blob = "{blob}"',
                                 f'AI-Review = "{level}"', f"AI-Reviewed-by = {json.dumps(reviewer)}",
                                 'AI-Review-Findings = "none"'])
    r.commit("review")
    desc = r.d.parent / "description"
    desc.write_text(DECL)
    args = ("--base", "main", "--declare-from", str(desc), "--author", "Dev")
    code, out = r.cli("check-pr", "--topic", "topic", *args)
    legacy, text = r.cli("lint", *args)
    assert legacy == code, out + text
    return code, json.loads(out)["candidate"]["output"]


@pytest.mark.parametrize("reviewer", [
    f"{OTHER}, reviews/new.md",
    f"{OTHER},reviews/new.md",
    f"{OTHER}, independent review of src/solver.py, ./reviews/new.md",
    f"{OTHER}, new session, https://example.org/review/12",
    [OTHER, "reviews/new.md"],
    [OTHER, "https://example.org/review/12"],
    [f"{OTHER}, new session", "reviews/new.md"],
    [WRITER, OTHER, "reviews/new.md"],  # two reviewers, one of them another model than the writer
    [f"{WRITER}, new session", f"{OTHER}, new session, reviews/new.md"],
])
def test_a_reviewer_with_a_citation_passes(r, reviewer):
    code, out = judge(r, reviewer)
    assert code == 0, out


@pytest.mark.parametrize("reviewer", [
    f"{WRITER}, reviews/new.md",
    [WRITER, "reviews/new.md"],
    [WRITER, "./reviews/new.md"],
    [WRITER, "https://example.org/review/12"],
    [WRITER, "reviews/old.md", "reviews/new.md"],
    [f"{WRITER}, reviews/new.md", "reviews/new.md"],
])
def test_a_report_is_no_second_reviewer(r, reviewer):
    code, out = judge(r, reviewer)
    assert code == 1 and "names only models that wrote it" in out, out


@pytest.mark.parametrize("reviewer", [
    "reviews/new.md",
    ["reviews/new.md"],
    ["https://example.org/review/12"],
    ["reviews/other.md", "reviews/new.md"],
])
def test_a_report_alone_names_no_model(r, reviewer):
    code, out = judge(r, reviewer)
    assert code == 1 and ("names no model" in out or "A2 needs AI-Reviewed-by (reviewing model" in out), out


@pytest.mark.parametrize("reviewer,message", [
    (f"{OTHER}, independent review of src/solver.py, reviews/missing.md", "reviews/missing.md isn't in this change"),
    (f"{OTHER}, independent review of src/solver.py", "last item"),
    (f"{OTHER}, src/solver.py, new session", "last item"),
    (f"{OTHER}, reviews/new.md, new session", "last item"),
    (f"{OTHER}, see reviews/new.md", "last item"),
    (f"{OTHER}, https://example.org/review/12, new session", "last item"),
    (f"{OTHER}, report at https://example.org/review/12", "last item"),
    ([OTHER, "reviews/new.md", "reviews/missing.md"], "reviews/missing.md isn't in this change"),
    (OTHER, "last item"),
    (f"{OTHER}, reviews", "last item"),
])
def test_only_the_last_item_is_the_citation(r, reviewer, message):
    code, out = judge(r, reviewer)
    assert code == 1 and message in out, out


def test_a_report_may_have_any_name(r):
    r.write("reviews/second opinion", ["the report"])
    code, out = judge(r, f"{OTHER}, reviews/second opinion")
    assert code == 0, out
    code, out = judge(r, [OTHER, "reviews/second opinion"])
    assert code == 0, out
    code, out = judge(r, [WRITER, "reviews/second opinion"])
    assert code == 1 and "names only models that wrote it" in out, out
    code, out = judge(r, ["reviews/second opinion"])
    assert code == 1 and "A2 needs AI-Reviewed-by" in out, out


def test_a_link_to_the_report_is_no_report(r):
    (r.d / "reviews/link.md").symlink_to("new.md")
    code, out = judge(r, f"{OTHER}, reviews/link.md")
    assert code == 1 and "isn't a regular file" in out, out


def test_a1_needs_no_report(r):
    code, out = judge(r, f"{WRITER}, new session", level="A1")
    assert code == 1 and "report" not in out and "needs at least A2" in out, out


def test_landed_records_read_as_before():
    d = Declaration.from_mapping({"AI-Generation": "G2", "Human-Review": "H1", "AI-Review": "A2", "Assisted-by": WRITER,
                                  "Reviewed-by": "Dev", "AI-Reviewed-by": ["reviews/old.md"]}, "landed")
    assert validate(d) == []
    assert any("names no model" in e for e in validate(d, gate=True))


def test_what_is_no_model():
    for name in ("reviews/a.md", "reviews/pull 7.md", "report.PDF", "https://x.org/1", "src/a.py, new session"):
        assert names_report(name), name
    for name in ("", OTHER, "anthropic/claude-opus-5.5", "z-ai/glm-4.5-air", "Cursor (GPT Sol), reviews/a.md"):
        assert not names_report(name), name


def test_attest_wants_the_same_citation(r):
    """It knows the reviewer, not the description's writer, and the report may be written after the record."""
    args = ("attest", "--self", "-a", "A2", "--findings", "none", "--to", "reviews/pr.toml")
    code, out = r.cli(*args, "--ai-reviewed-by", f"{OTHER}, review of src/solver.py")
    assert code == 2 and "last item" in out, out
    code, out = r.cli(*args, "--ai-reviewed-by", "reviews/new.md")
    assert code == 2 and "names no model" in out, out
    code, out = r.cli(*args, "--ai-reviewed-by", OTHER, "--ai-reviewed-by", "reviews/new.md")
    assert code == 0, out
