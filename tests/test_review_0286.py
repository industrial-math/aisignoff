"""The findings of the review of the whole codebase at 0.28.6 (reviews/2026-12-03-v0.28.6-sol.md): a nested merge
with a higher generation, a record file under the name of one gc deleted, a draft that lands as a record, a binary
renamed into a subproject and the cache, a review of the file at a reused path, the correction of an excluded file,
attest and the rule of the reviewed path, and the request workflow's dispatch without the pull request."""
import json
import os

import pytest

from test_gate import CATCH_ALL, RANKING  # noqa: F401
from test_review_018 import HIST, Repo, no_ci  # noqa: F401

G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Dev\nAI-Review: A0\n"
G3 = "AI-Generation: G3\nAssisted-by: Claude Opus 5.5 (Anthropic)\nHuman-Review: H1\nReviewed-by: Dev\nAI-Review: A0\n"
SONNET = "Claude Sonnet 6 (Anthropic)"  # tier 1 in RANKING


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    return Repo(d)


def files(repo, *args):
    code, out = repo.cli("report", "--json", *args)
    assert code == 0, out
    return {f["path"]: f for f in json.loads(out)["files"]}


def record(sha, who, report, findings, level="A1"):
    return (f'[[attestations]]\ncommit = "{sha}"\nAI-Review = "{level}"\nAI-Reviewed-by = ["{who}, {report}"]\n'
            f'AI-Review-Findings = "{findings}"\n')


# ---------------------------------------------------------------- 1. a nested merge
def test_a_merge_inside_the_branch_that_says_a_higher_generation_fails(repo, tmp_path):
    repo.g("switch", "-qc", "feature")
    repo.g("switch", "-qc", "child")
    repo.write("feature.txt", ["x"])
    repo.commit("child work")
    repo.g("switch", "-q", "feature")
    repo.g("merge", "-q", "--no-ff", "-m", "Merge child\n\n" + G3, "child")
    code, out = repo.pr_check("feature", G0, tmp_path)
    assert code == 1 and "says G3, above the G0 of the pull request" in out


# ---------------------------------------------------------------- 2. a record under a name gc deleted
def test_a_record_under_a_name_gc_deleted_is_new_and_checked(repo, tmp_path):
    repo.write(".github/aisignoff-gate.toml", ['version = 1\ninherit = false\n' + RANKING.split("\n", 2)[2] + CATCH_ALL
                                               + '\n[[review]]\npath = "src/**"\nmin-tier = { A1 = 0, A2 = 2 }\n'])
    repo.write("src/code.txt", ["one"])
    first = repo.commit("code\n\n" + G0)
    repo.write("reviews/r1.md", ["first"])
    repo.write("reviews/code.toml", [record(first, f"{SONNET}, new session", "reviews/r1.md", "none")])
    repo.commit("review")
    repo.write("src/code.txt", ["two"])
    second = repo.commit("replace\n\n" + G0)
    os.unlink(repo.d / "reviews/code.toml")  # gc: it covers no line any more
    repo.commit("gc")
    repo.g("switch", "-qc", "review")
    repo.write("reviews/r2.md", ["second"])
    repo.write("reviews/code.toml", [record(second, f"{SONNET}, new session", "reviews/r2.md", "none", "A2")])
    repo.commit("a review under the old name")
    code, out = repo.pr_check("review", "", tmp_path)
    assert code == 1 and "the gate needs tier 2 for an A2 review of src/code.txt" in out


# ---------------------------------------------------------------- 3. a draft that lands as a record
def test_a_record_dates_from_when_it_landed_not_from_a_draft_elsewhere(repo):
    repo.write("code.txt", ["one"])
    sha = repo.commit("code\n\n" + G0)
    critical = record(sha, "Reviewer, new session", "reviews/r.md", "critical")
    repo.write("reviews/r.md", ["report"])
    repo.write("draft.toml", [critical])  # outside the review folder: no record
    repo.commit("a draft\n\n" + G0)
    repo.write("reviews/initial.toml", [record(sha, "Reviewer, new session", "reviews/r.md", "none")])
    repo.commit("a clean review")
    repo.write("reviews/new.toml", [critical])
    repo.commit("the critical review lands")
    assert files(repo)["code.txt"]["Findings"] == "F3"


# ---------------------------------------------------------------- 4. a binary renamed into a subproject
def test_a_binary_renamed_into_a_subproject_keeps_its_owner_in_the_shared_cache(tmp_path, monkeypatch):
    monkeypatch.delenv("AISIGNOFF_NO_CACHE", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    (tmp_path / "r").mkdir()
    repo = Repo(tmp_path / "r")
    (repo.d / "pkg").mkdir()
    (repo.d / "pkg" / "SIGNOFF.toml").write_text(HIST)
    (repo.d / "asset.bin").write_bytes(b"\0xyz")
    repo.commit("asset\n\n" + G3)
    repo.g("mv", "asset.bin", "pkg/asset.bin")
    repo.commit("move\n\n" + G0)
    sub = Repo.__new__(Repo)
    sub.d = repo.d / "pkg"
    assert files(sub)["asset.bin"]["AI-Generation"] == "G3"  # fills the cache first
    assert files(repo)["pkg/asset.bin"]["AI-Generation"] == "G3"


# ---------------------------------------------------------------- 5. a review of the file at a reused path
def test_a_review_of_the_file_at_a_reused_path_survives_its_next_edit(repo):
    repo.write("entry.txt", ["old"])
    repo.commit("entry\n\n" + G0)
    repo.g("mv", "entry.txt", "new-entry.txt")
    repo.commit("rename\n\n" + G0)
    repo.write("entry.txt", ["shim one", "shim two"])
    repo.commit("a shim\n\n" + G0)
    repo.write("reviews/r.md", ["report"])
    code, out = repo.cli("attest", "entry.txt", "-a", "A1", "--ai-reviewed-by", "Reviewer, new session", "--report", "reviews/r.md",
                         "--findings", "critical", "--to", "reviews/shim.toml")
    assert code == 0, out
    repo.commit("review the shim")
    repo.write("entry.txt", ["shim one", "shim two, edited"])
    repo.commit("edit\n\n" + G0)
    lines = {n: p["Findings"] for p in files(repo)["entry.txt"]["parts"] for a, b in p["runs"] for n in range(a, b + 1)}
    assert lines[1] == "F3"


# ---------------------------------------------------------------- 6. the correction of an excluded file
def test_removing_the_correction_of_an_excluded_file_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    toml = HIST.replace("[history]", 'exclude = ["hidden/**"]\n\n[history]')
    repo = Repo(tmp_path / "r", toml)
    repo.write("visible.txt", ["y"])
    repo.commit("visible\n\n" + G0)
    repo.write("hidden/code.txt", ["x"])
    sha = repo.commit("hidden\n\n" + G0)
    code, out = repo.cli("correct", sha, "-g", "G3", "--assisted-by", "Claude Opus 5.5 (Anthropic)")
    assert code == 0, out
    repo.commit("correct\n\n" + G0)
    repo.g("switch", "-qc", "pr")
    (repo.d / "SIGNOFF.toml").write_text(toml)
    repo.commit("drop it")
    desc = tmp_path / "d.md"
    desc.write_text(G0)
    code, out = repo.cli("lint", "--declare-from", str(desc), "--base", "main")
    assert code == 1 and "removes SIGNOFF.toml [[commits]] entry 1" in out


# ---------------------------------------------------------------- 7. attest and the rule of the reviewed path
def test_attest_judges_the_reviewer_by_the_rule_of_the_attested_files(repo):
    repo.write(".github/aisignoff-gate.toml", ['version = 1\ninherit = false\n' + RANKING.split("\n", 2)[2] + CATCH_ALL
                                               + '\n[[review]]\npath = "**"\nmin-tier = { A1 = 0, A2 = 2 }\n'
                                               + '\n[[review]]\npath = "docs/**"\nmin-tier = { A1 = 0, A2 = 1 }\n'])
    repo.write("docs/guide.txt", ["guide"])
    repo.write("src/code.txt", ["code"])
    repo.commit("files\n\n" + G0)
    repo.write("reviews/report.md", ["report"])
    who = f"{SONNET}, new session"
    code, out = repo.cli("attest", "docs/guide.txt", "-a", "A2", "--ai-reviewed-by", who, "--report", "reviews/report.md", "--findings", "none",
                         "--to", "reviews/docs.toml")
    assert code == 0, out
    code, out = repo.cli("attest", "src/code.txt", "-a", "A2", "--ai-reviewed-by", who, "--report", "reviews/report.md", "--findings", "none",
                         "--to", "reviews/src.toml")
    assert code == 2 and "needs tier 2" in out


# ---------------------------------------------------------------- 8. the request workflow's dispatch
def test_the_request_workflow_never_starts_a_check_without_the_pull_request():
    from pathlib import Path
    text = (Path(__file__).parents[1] / "examples/workflows/signoff-request.yml").read_text(encoding="utf-8")
    assert 'dispatches", {"ref": BRANCH})' not in text  # no retry without the "pull-request" input
    assert "has no 'pull-request' input" in text
