"""Every new A1, A2 and A3 names at least one model that reviewed (0.59.0, contract 6.7): neither a report nor a
self-check nor a vendor alone is one, and with a ranking one of the reviewers has the tier. The writer's preflight and
both binding checks agree. Reproductions of the reviews of 0.58.0 (GPT Astra's and GPT Sol's first findings)."""
import pytest

from aisignoff.model import Declaration, validate
from test_review_018 import no_ci  # noqa: F401
from test_review_059_report_key import OTHER, WRITER, judge, verdict
from test_split_checks import GATE, STRICT, proposal

NOVA = "Nova (Vendor)"
RANKED = STRICT + ('min-tier = 4\n[[model]]\nname = "Claude Opus"\ntier = 4\n[[model]]\nname = "GPT Sol"\ntier = 4\n'
                   '[[model]]\nname = "Nova"\ntier = 1\n')


def edited(tmp_path, monkeypatch, gate):
    r = proposal(tmp_path, monkeypatch, **{GATE: gate})
    r.write("src/solver.py", ["edited"])
    r.write("reviews/new.md", ["the report"])
    r.commit("edit")
    return r


@pytest.fixture(params=["unranked", "ranked"])
def r(request, tmp_path, monkeypatch):
    return edited(tmp_path, monkeypatch, RANKED if request.param == "ranked" else STRICT)


NOBODY = [
    ("reviews/report.md", "names 'reviews/report.md', a path or a link"),
    (["reviews/a1.md"], "names 'reviews/a1.md', a path or a link"),
    (["https://example.org/r"], "a path or a link"),
    (f"{OTHER}, self-check", "names only a self-check"),
    ([f"{OTHER}, self-check", "reviews/new.md"], "names only a self-check"),
]


@pytest.mark.parametrize("level", ["A1", "A2", "A3"])
@pytest.mark.parametrize("reviewer,message", NOBODY)
def test_a_claim_without_a_reviewer_fails(r, level, reviewer, message):
    code, out = judge(r, reviewer, None if level == "A1" else "reviews/new.md", level)
    assert code == 1 and message in out, out


@pytest.mark.parametrize("level", ["A1", "A2", "A3"])
@pytest.mark.parametrize("reviewer", ["Anthropic", "6.2", "OpenAI, new session", [f"{OTHER}, self-check", "Anthropic"]])
def test_a_vendor_or_version_alone_is_no_reviewer(tmp_path, monkeypatch, level, reviewer):
    r = edited(tmp_path, monkeypatch, STRICT)
    code, out = judge(r, reviewer, "reviews/new.md", level)
    assert code == 1 and "names no model that reviewed" in out, out


def test_a_self_check_by_another_model_is_no_second_reviewer(tmp_path, monkeypatch):
    r = edited(tmp_path, monkeypatch, STRICT)
    code, out = judge(r, [WRITER, f"{OTHER}, self-check"], "reviews/new.md")
    assert code == 1 and "names only models that wrote it" in out, out


@pytest.mark.parametrize("reviewer", [f"{WRITER}, new session", [WRITER, NOVA], OTHER])
def test_a1_takes_the_same_model_and_needs_no_report(r, reviewer):
    code, out = judge(r, reviewer, level="A1")
    assert code == 0, out


@pytest.mark.parametrize("reviewer,message", [
    (NOVA, "the reviewer is tier 1, and the gate needs tier 4"),
    ("Mystery 3", "'Mystery 3' isn't a model of the gate's ranking"),
    ([WRITER, "Mystery 3"], "'Mystery 3' isn't a model of the gate's ranking"),
    ([NOVA, f"{OTHER}, self-check"], "the reviewer is tier 1, and the gate needs tier 4"),
])
def test_a_ranked_a1_needs_a_reviewer_of_its_tier(tmp_path, monkeypatch, reviewer, message):
    r = edited(tmp_path, monkeypatch, RANKED)
    code, out = judge(r, reviewer, level="A1")
    assert code == 1 and message in out, out


@pytest.mark.parametrize("ranked", [False, True])
def test_a_later_review_of_a_landed_commit_names_a_reviewer_too(tmp_path, monkeypatch, ranked):
    r = proposal(tmp_path, monkeypatch, **{GATE: RANKED if ranked else STRICT})
    sha, blob = r.g("rev-parse", "main"), r.g("rev-parse", "main:f.py")
    for target in (f'commit = "{sha}"', f'commit = "{sha}"\npath = "f.py"', f'path = "f.py"\nblob = "{blob}"'):
        for who, expected in (("OpenAI", 1), (f"{OTHER}, self-check", 1), (OTHER, 0)):
            r.write("reviews/later.toml", [f'[[attestations]]\n{target}\nAI-Review = "A1"\nAI-Reviewed-by = "{who}"\n'
                                           'AI-Review-Findings = "none"'])
            r.commit("a later review")
            code, out = verdict(r)
            assert code == expected, (target, who, out)


def test_attest_refuses_what_the_checks_refuse(r):
    args = ("attest", "--self", "-a", "A1", "--findings", "none", "--to", "reviews/pr.toml", "--ai-reviewed-by")
    for who in ("reviews/report.md", "Anthropic", f"{OTHER}, self-check"):
        code, out = r.cli(*args, who)
        assert code == 2 and not (r.d / "reviews/pr.toml").exists(), out
    code, out = r.cli(*args, f"{WRITER}, new session")
    assert code == 0, out
    r.commit("review")
    assert verdict(r)[0] == 0


def test_a_landed_a1_is_not_judged_again():
    for who in ("reviews/a1.md", "Anthropic", f"{OTHER}, self-check"):
        d = Declaration("G3", "H1", "A1", (WRITER,), ("Dev",), (who,), "landed")
        assert validate(d) == [] and len(validate(d, gate=True)) == 1
