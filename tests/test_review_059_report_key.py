"""The report of an AI review has a key of its own in a record entry, AI-Review-Report (0.59.0, contract 4.4.2 and 6.7),
and AI-Reviewed-by of a new entry names the reviewing models only. Landed records read as before, with the report in
AI-Reviewed-by as well. Replaces the tests of 0.57's citation, the last item of AI-Reviewed-by."""
import json

import pytest

from aisignoff.config import ConfigError, parse_record_file
from aisignoff.model import Declaration, path_items, reviewer_names, validate
from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import GATE, STRICT, proposal

WRITER, OTHER = "Claude Opus 5.5 (Anthropic)", "GPT Sol (OpenAI)"
RANKED = STRICT.replace('"A1"', '"A2"') + ('[[model]]\nname = "Claude Opus"\nvendor = "Anthropic"\ntier = 3\n'
                                           '[[model]]\nname = "GPT Sol"\nvendor = "OpenAI"\ntier = 3\n')
MOVE_IT = "Give the report in AI-Review-Report"


@pytest.fixture(params=["unranked", "ranked"])
def r(request, tmp_path, monkeypatch):
    gate = RANKED if request.param == "ranked" else STRICT.replace('"A1"', '"A2"')
    r = proposal(tmp_path, monkeypatch, **{GATE: gate})
    r.write("src/solver.py", ["edited"])
    r.write("reviews/new.md", ["the report"])
    r.commit("edit")
    return r


def record(r, reviewer, report=None, level="A2", name="new"):
    blob = r.g("rev-parse", "HEAD:src/solver.py")
    r.write(f"reviews/{name}.toml", [
        "[[attestations]]", 'commit = "self"', 'path = "src/solver.py"', f'blob = "{blob}"', f'AI-Review = "{level}"',
        f"AI-Reviewed-by = {json.dumps(reviewer)}", *([f"AI-Review-Report = {json.dumps(report)}"] if report else []),
        'AI-Review-Findings = "none"'])
    r.commit("review")


def verdict(r):
    """The exit code and the output of check-pr, with which the binding lint agrees."""
    desc = r.d.parent / "description"
    desc.write_text(DECL)
    args = ("--base", "main", "--declare-from", str(desc), "--author", "Dev")
    code, out = r.cli("check-pr", "--topic", "topic", *args)
    legacy, text = r.cli("lint", *args)
    assert legacy == code, out + text
    return code, json.loads(out)["candidate"]["output"]


def judge(r, reviewer, report=None, level="A2"):
    record(r, reviewer, report, level)
    return verdict(r)


@pytest.mark.parametrize("reviewer,report", [
    (OTHER, "reviews/new.md"),
    (OTHER, "./reviews/new.md"),
    ([OTHER], "https://example.org/review/12"),
    (f"{OTHER}, new session", "https://example.org/a,b(c)?x=1"),
    ([WRITER, OTHER], "reviews/new.md"),  # two reviewers, one of them another model than the writer
])
def test_models_and_a_report_pass(r, reviewer, report):
    code, out = judge(r, reviewer, report)
    assert code == 0, out


@pytest.mark.parametrize("reviewer", [
    f"{OTHER}, reviews/new.md",
    f"{OTHER},reviews/new.md",
    [OTHER, "reviews/new.md"],
    [OTHER, "https://example.org/review/12"],
    f"{OTHER}, see reviews/new.md",
    f"{OTHER}, reviews/new.md, new session",
    f"{OTHER}, report at https://example.org/review/12",
    [OTHER, "reviews/report"],  # no suffix
    [OTHER, "new.md"],          # no folder
    [OTHER, "reviews\\new"],
    "reviews/new.md",
    "openai/gpt-sol",           # a model's name has no slash: the one rule, without a guess what it may be
])
@pytest.mark.parametrize("report", [None, "reviews/new.md"])
def test_a_path_or_link_among_the_reviewers_is_an_error(r, reviewer, report):
    code, out = judge(r, reviewer, report)
    assert code == 1 and MOVE_IT in out, out
    assert "isn't a model of the gate's ranking" not in out, out  # said once, as what it is


def test_the_report_itself_is_no_reviewer_whatever_its_name(r):
    r.write("report", ["the report"])
    code, out = judge(r, [WRITER, "report"], "report")
    assert code == 1 and "AI-Reviewed-by names 'report'" in out and "names only models that wrote it" in out, out


@pytest.mark.parametrize("report,message", [
    (None, "A2 needs its review report in AI-Review-Report"),
    ("reviews/missing.md", "reviews/missing.md isn't in this change"),
    ("see reviews/new.md", "see reviews/new.md isn't in this change"),
    ("reviews", "the review report reviews isn't in this change"),
    ("f.py", "f.py isn't part of this change"),
    ("../../out.md", "is outside the repository"),
    ("https://", "isn't in this change"),
    ("https://example.org/a b", "isn't in this change"),
])
def test_the_report_is_exactly_one_file_of_the_change_or_a_link(r, report, message):
    code, out = judge(r, OTHER, report)
    assert code == 1 and message in out, out


def test_a_report_may_have_any_name(r):
    for name in ("reviews/second opinion", "reviews/a, b.md", "reviews/report", "reviews/notes"):
        r.write(name, ["the report"])
        code, out = judge(r, OTHER, name)
        assert code == 0, out
        code, out = judge(r, WRITER, name)
        assert code == 1 and "names only models that wrote it" in out, out


def test_a_symlink_is_no_report(r):
    (r.d / "reviews/link.md").symlink_to("new.md")
    code, out = judge(r, OTHER, "reviews/link.md")
    assert code == 1 and "isn't a regular file" in out, out


def test_a1_may_give_a_report_which_is_checked_then(r):
    for report in (None, "reviews/new.md"):
        code, out = judge(r, f"{WRITER}, new session", report, level="A1")
        assert code == 1 and "report" not in out and "needs at least A2" in out, out
    code, out = judge(r, WRITER, "reviews/missing.md", level="A1")
    assert code == 1 and "reviews/missing.md isn't in this change" in out, out


# ---------------------------------------------------------------- the parser
def entry(*lines):
    return "\n".join(["[[attestations]]", 'commit = "self"', 'AI-Review = "A1"', 'AI-Reviewed-by = "M"', *lines])


def test_the_key_is_one_string_of_a_record_entry(tmp_path):
    a, = parse_record_file(entry('ai-review-report = "reviews/r.md"'), "reviews/r.toml")
    assert a.values["AI-Review-Report"] == "reviews/r.md"
    for value in ('["reviews/r.md"]', '""', '" "', "1"):
        with pytest.raises(ConfigError, match="must be one string"):
            parse_record_file(entry(f"AI-Review-Report = {value}"), "reviews/r.toml")


@pytest.mark.parametrize("table", ['[[annotations]]\npath = "**"', '[[commits]]\ncommit = "' + "a" * 40 + '"'])
def test_signoff_toml_never_has_the_key(tmp_path, table):
    from aisignoff.config import load_text
    with pytest.raises(ConfigError, match="AI-Review-Report goes into the entry of an AI review in a record file"):
        load_text(HIST + f'\n{table}\nAI-Review-Report = "reviews/r.md"\n', tmp_path / "SIGNOFF.toml")


def test_a_description_with_a_report_line_names_an_ai_review():
    from aisignoff.history import message_ai_review_problems
    assert message_ai_review_problems(DECL + "AI-Review-Report:\n") == []
    assert ["its AI-Review-Report line" in p for p in message_ai_review_problems(DECL + "AI-Review-Report: r.md\n")] == [True]


# ---------------------------------------------------------------- records that have landed
def test_a_landed_record_with_its_report_among_the_names_reads_as_before(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write("src/solver.py", ["landed"])
    r.write("reviews/old.md", ["report"])
    sol = f"{OTHER}, reviews/old.md"
    r.g("add", "-A")
    r.write("reviews/old.toml", ["[[attestations]]", 'commit = "self"', 'path = "src/solver.py"',
                                 f'blob = "{r.g("rev-parse", ":src/solver.py")}"', 'AI-Review = "A2"',
                                 f'AI-Reviewed-by = "{sol}"', 'AI-Review-Findings = "none"'])
    r.commit("landed before 0.59\n\n" + DECL)
    code, out = r.cli("lint", "--landed", "--strict")
    assert code == 0, out
    code, out = r.cli("report", "--json", "--landed")
    data = json.loads(out)
    line = next(f for f in data["files"] if f["path"] == "src/solver.py")
    assert (line["AI-Review"], line["Findings"], line["AI-Reviewed-by"]) == ("A2", "F0", [sol])
    assert [e["report"] for e in data["review_entries"]] == [None]
    # an ordinary change on top of it isn't judged by it
    r.g("switch", "-qC", "topic")
    r.write("src/other.py", ["new"])
    r.commit("another file")
    assert verdict(r)[0] == 0


def test_landed_names_are_not_judged_by_their_form():
    d = Declaration.from_mapping({"AI-Generation": "G2", "Human-Review": "H1", "AI-Review": "A2", "Assisted-by": WRITER,
                                  "Reviewed-by": "Dev", "AI-Reviewed-by": ["reviews/old.md"]}, "landed")
    assert validate(d) == []


def test_the_report_of_an_entry_is_in_the_json(r):
    record(r, OTHER, "reviews/new.md")
    code, out = r.cli("report", "--json")
    assert [(e["file"], e["report"]) for e in json.loads(out)["review_entries"]] == [("reviews/new.toml", "reviews/new.md")]


def test_path_items_and_reviewer_names():
    assert path_items([OTHER, "Claude Opus 5.5 (Anthropic) [effort=high], new session", "Z.ai GLM-4.5-Air"]) == []
    for name in ("reviews/a.md", "report.PDF", "https://x.org/1", "reviews/report", "z-ai/glm-4.5-air", "report"):
        assert path_items([f"{OTHER}, {name}"], "report") == [name]
        assert reviewer_names([f"{OTHER}, {name}, new session", name], "report") == (f"{OTHER}, new session",)


# ---------------------------------------------------------------- the writer
def test_attest_writes_the_report_into_its_key(r):
    args = ("attest", "--self", "-a", "A2", "--findings", "none", "--to", "reviews/pr.toml", "--ai-reviewed-by")
    for who, more, message in (
            (OTHER, (), "A2 needs its review report"),
            (f"{OTHER}, reviews/new.md", (), MOVE_IT),
            (f"{OTHER}, reviews/new.md", ("--report", "reviews/new.md"), MOVE_IT),
            ("reviews/new.md", ("--report", "reviews/new.md"), MOVE_IT),
            (OTHER, ("--report", "reviews"), "isn't a regular file"),
            (OTHER, ("--report", "../../x.md"), "outside the repository"),
            (OTHER, ("--report", " "), "--report must be a path or a URL"),
            (OTHER, ("--report", "a\nb"), "--report must be a path or a URL")):
        code, out = r.cli(*args, who, *more)
        assert code == 2 and message in out, out
        assert not (r.d / "reviews/pr.toml").exists()
    code, out = r.cli(*args, OTHER, "--report", "reviews/later.md")  # it may be written after the record
    assert code == 0, out
    assert f'AI-Reviewed-by = ["{OTHER}"]\nAI-Review-Report = "reviews/later.md"\n' in (r.d / "reviews/pr.toml").read_text()
    r.write("reviews/later.md", ["the report"])
    r.commit("review")
    assert verdict(r)[0] == 0


def test_a_report_belongs_to_an_ai_review(r):
    code, out = r.cli("attest", "f.py", "-H", "H2", "--reviewed-by", "Dev", "--report", "reviews/new.md")
    assert code == 2 and "--report belongs to an independent AI review" in out, out
