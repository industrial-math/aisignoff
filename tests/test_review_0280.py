"""The findings of the independent review of 0.28.0 (reviews/2026-12-01-v0.28.0-sol.md): the gate judged the
history of lines a review records, a mixed pair of reviewers, the rules of the merge base, files that aren't
resolved line by line, what commands write, an organisation's default that can't be read, an invalid path and an
init that stopped half way."""
import pytest

from aisignoff import gate
from aisignoff.gate import GateError, check, merge, parse
from test_gate import CATCH_ALL, RANKING, decl, rules  # noqa: F401
from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401

GATE = RANKING + CATCH_ALL


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    return Repo(d)


def description(tmp_path, effort="high", extra=""):
    p = tmp_path / "d.md"
    p.write_text(DECL.replace("Claude Opus 5.5 (Anthropic)", f"Claude Opus 6 (Anthropic) [effort={effort}]") + extra)
    return str(p)


# ---------------------------------------------------------------- 3. a review of landed lines judges the review only
def test_a_review_of_lines_by_an_unranked_writer_is_judged_by_its_reviewer(repo, tmp_path):
    repo.write("a.py", ["x"])
    sha = repo.commit("old code\n\n" + DECL.replace("Claude Opus 5.5 (Anthropic)", "Old Model (Vendor)"))
    repo.write(".github/aisignoff-gate.toml", [GATE + '\n[[review]]\npath = "**"\nmin-human = "H3"\n'])
    repo.commit("the gate\n\n" + DECL)
    repo.g("switch", "-qc", "review")
    repo.write("reviews/r.md", ["report"])
    record = ('[[attestations]]\ncommit = "{sha}"\nAI-Review = "A2"\nAI-Reviewed-by = ["{who}"]\nAI-Review-Report = "reviews/r.md"\n'
              'AI-Review-Findings = "none"')
    repo.write("reviews/r.toml", [record.format(sha=sha, who="GPT Sol 6.2 (OpenAI) [effort=high]")])
    repo.commit("review")
    code, out = repo.pr_check("review", "", tmp_path)
    assert code == 0, out  # neither the old writer's name nor the line's old H1 is judged
    repo.g("switch", "-q", "review")
    repo.write("reviews/r.toml", [record.format(sha=sha, who="Mystery Reviewer")])
    repo.commit("an unranked reviewer")
    code, out = repo.pr_check("review", "", tmp_path)
    assert code == 1 and "'Mystery Reviewer' isn't a model of the gate's ranking" in out


# ---------------------------------------------------------------- 2. one reviewer meets both requirements
def test_a2_needs_one_reviewer_that_is_both_another_model_and_capable():
    g = rules()
    writer = ("Claude Opus 6 (Anthropic) [effort=high]",)  # tier 3
    pair = ("Claude Opus 6 (Anthropic) [effort=high], reviews/r.md", "Claude Sonnet 6 (Anthropic), reviews/r.md")
    assert any("the reviewer is tier 1, and the gate needs tier 3" in p
               for p in check(g, "a.py", decl(assisted=writer, a="A2", reviewers=pair)))
    good = pair + ("GPT Sol 6.2 (OpenAI) [effort=xhigh], reviews/r.md",)
    assert check(g, "a.py", decl(assisted=writer, a="A2", reviewers=good)) == []


# ---------------------------------------------------------------- 1. the rules of the branch as it is now
def test_a_rule_tightened_after_the_fork_applies(repo, tmp_path):
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.commit("the gate\n\n" + DECL)
    repo.g("switch", "-qc", "feature")
    repo.write("src/a.py", ["x"])
    repo.commit("change")
    repo.g("switch", "-q", "main")
    repo.write(".github/aisignoff-gate.toml", [GATE + '\n[[develop]]\npath = "src/**"\nmin-tier = 4\n'])
    repo.commit("tighten\n\n" + DECL)
    repo.g("switch", "-q", "feature")
    code, out = repo.cli("lint", "--declare-from", description(tmp_path), "--base", "main")
    assert code == 1 and "target moved" in out, out
    repo.g("merge", "-q", "--no-ff", "-m", "sync main", "main")
    code, out = repo.cli("lint", "--declare-from", description(tmp_path), "--base", "main")
    assert code == 1 and "below the tier 4" in out


# ---------------------------------------------------------------- 4. files not resolved line by line
def test_without_history_no_gate_applies(repo, tmp_path):
    """0.31: without [history] the declarations are static: no gate checks what a change declares."""
    static = HIST.replace('[history]\nenabled = true\ndefault-branch = "main"\n', "")
    repo.write("SIGNOFF.toml", [static.replace('Reviewed-by = ["Dev"]', 'Reviewed-by = ["Dev"]\nAI-Review = "A0"')])
    repo.write(".github/aisignoff-gate.toml", [GATE + '\n[[develop]]\npath = "src/**"\nmin-tier = 4\n'])
    repo.commit("file level\n\n" + DECL)
    repo.g("switch", "-qc", "feature")
    repo.write("src/a.py", ["x"])
    repo.commit("change")
    code, out = repo.cli("lint", "--declare-from", description(tmp_path), "--base", "main")
    assert code == 0 and "below the tier 4" not in out, out


# ---------------------------------------------------------------- 5. what commands and pull requests write
def test_commands_and_pull_requests_refuse_unranked_models(repo, tmp_path, monkeypatch):
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.write("a.py", ["x"])
    sha = repo.commit("the gate\n\n" + DECL)
    monkeypatch.chdir(repo.d)
    code, out = repo.cli("annotate", "a.py", "-g", "G3", "-H", "H1", "--assisted-by", "Mystery 1",
                         "--reviewed-by", "Dev")
    assert code == 2 and "the gate's rules refuse it" in out
    code, out = repo.cli("correct", sha, "-g", "G2", "--assisted-by", "Mystery 1")
    assert code == 2 and "isn't a model of the gate's ranking" in out
    code, out = repo.cli("attest", "a.py", "-a", "A1", "--findings", "none", "--ai-reviewed-by", "Mystery 1, x")
    assert code == 2 and "the gate's rules refuse it" in out
    repo.g("switch", "-qc", "feature")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write('\n[[annotations]]\npath = "a.py"\nAI-Generation = "G3"\nHuman-Review = "H1"\n'
                 'Assisted-by = ["Mystery 1"]\nReviewed-by = ["Dev"]\n')
    repo.commit("annotate by hand")
    code, out = repo.cli("lint", "--declare-from", description(tmp_path), "--base", "main")
    assert code == 1 and "[[annotations]]" in out and "isn't a model of the gate's ranking" in out


# ---------------------------------------------------------------- 6. a default that must be read
def test_a_required_default_that_cant_be_found_stops_the_check(tmp_path):
    d = tmp_path / "r"
    d.mkdir()
    r = Repo(d)
    r.g("remote", "add", "origin", "https://github.com/someorg/somerepo.git")
    r.write(".github/aisignoff-gate.toml", ['version = 1\ninherit = "required"\n' + CATCH_ALL])
    r.commit("gate\n\n" + DECL)
    gate._org_cache.clear()
    with pytest.raises(GateError, match='inherit = "required"'):
        gate.load(d, r.g("rev-parse", "HEAD"), fetch=lambda *a: None)  # 404: maybe only not readable
    gate._org_cache.clear()


# ---------------------------------------------------------------- 7, 8
def test_an_invalid_path_is_a_configuration_error():
    with pytest.raises(GateError, match="'path' is required"):
        merge(None, parse(GATE + '\n[[develop]]\npath = 17\n', "t")[0])


def test_init_writes_nothing_when_the_gate_folder_cant_be_made(tmp_path):
    from aisignoff.cli import main
    (tmp_path / ".github").write_text("not a folder")
    code = main(["--root", str(tmp_path), "init", "-g", "G0", "-H", "H1", "--reviewed-by", "J", "--history",
                 "--no-agents-md"])
    assert code == 2 and not (tmp_path / "SIGNOFF.toml").exists()
