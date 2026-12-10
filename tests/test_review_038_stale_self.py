"""A "self" record is checked against what the branch holds now (0.38.0, the decision on finding 1 of the contract and
of the core logic in the review of 0.37.0): the check before the merge fails a change whose diff against the base, in
the files a "self" entry covers, differs between the record's commit (the last commit of the branch that changed the
record file) and HEAD. A merge from the base branch alone doesn't."""
import json

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"
REVIEWER = "GPT Sol (OpenAI), reviews/pr.md"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", [f"line {n}" for n in range(1, 21)])
    r.write("b.py", ["b"])
    r.commit("base\n\n" + DECL)
    (tmp_path / "desc.md").write_text(DECL)
    r.desc = str(tmp_path / "desc.md")
    return r


def edit(r, name, n, text):
    lines = (r.d / name).read_text().splitlines()
    lines[n - 1] = text
    r.write(name, lines)


def review(r, path=None, update=None, findings="none", report="reviews/pr.md"):
    """The reviewer's record of the change on the current branch, with its report, committed."""
    r.write(report, ["report", findings])
    args = ["attest", "--self", "-a", "A2", "--findings", findings, "--ai-reviewed-by", f"GPT Sol (OpenAI), {report}"]
    args += ["--update", update] if update else ["--to", "reviews/pr.toml"]
    code, out = r.cli(*args, *([path] if path else []))
    assert code == 0, out
    r.commit("review")


def check(r):
    return r.cli("lint", "--declare-from", r.desc, "--base", "main")


def test_a_later_commit_to_the_branch_makes_the_record_stale(repo):
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.commit("change")
    review(repo)
    code, out = check(repo)
    assert code == 0, out
    edit(repo, "a.py", 3, "pushed after the review")
    repo.write("c.py", ["never reviewed"])
    repo.commit("more")
    code, out = check(repo)
    assert code == 1, out
    assert "reviews/pr.toml [[attestations]] entry 1" in out and "a.py, c.py" in out and "--update" in out, out
    # report --json shows it with the check's problems
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    assert code == 0 and any("reviews/pr.toml" in p for p in json.loads(out)["pull_request"]["errors"]), out
    # reviewed again and recorded again, with this round's report: the record has a new commit
    review(repo, update="last", report="reviews/pr-2.md")
    code, out = check(repo)
    assert code == 0, out


def test_a_merge_from_the_base_branch_keeps_the_record(repo):
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.commit("change")
    review(repo)
    repo.g("checkout", "-q", "main")
    edit(repo, "a.py", 18, "main moves on, in the same file")
    repo.write("b.py", ["b", "main"])
    repo.commit("main\n\n" + DECL)
    repo.g("checkout", "-q", "pr")
    repo.g("merge", "-q", "--no-ff", "-m", "sync", "main")
    code, out = check(repo)
    assert code == 0, out


def test_a_record_of_one_file_is_stale_only_for_that_file(repo):
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.write("c.py", ["new"])
    repo.commit("change")
    review(repo, path="a.py")
    repo.write("c.py", ["new", "more"])
    repo.commit("more in c.py")
    code, out = check(repo)
    assert code == 0, out
    edit(repo, "a.py", 2, "changed again")
    repo.commit("a.py again")
    code, out = check(repo)
    assert code == 1 and "(this change in a.py)" in out and "differs since in a.py" in out, out


def test_a_stacked_pull_request_merged_into_the_branch_fails(repo):
    # 0.39.0: its record came in with a merge, which the check reports first (before whether it is stale)
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "the base pull request")
    repo.commit("base pr")
    repo.g("checkout", "-q", "-b", "stacked")
    repo.write("b.py", ["b", "stacked"])
    repo.commit("stacked")
    review(repo)  # the review of the stacked pull request
    repo.g("checkout", "-q", "pr")
    edit(repo, "a.py", 3, "the base pull request goes on")  # which the stacked one's reviewer never saw
    repo.commit("base pr, more")
    repo.g("merge", "-q", "--no-ff", "-m", "Merge the stacked pull request", "stacked")
    code, out = check(repo)
    assert code == 1 and "was made on another branch and merged into this one" in out, out
    assert "differs since" not in out, out


def test_only_commits_count(repo):
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.commit("change")
    # a record that isn't committed yet is the review of the work tree as it is
    repo.write("reviews/pr.md", ["report"])
    code, out = repo.cli("attest", "--self", "-a", "A2", "--findings", "none", "--ai-reviewed-by", REVIEWER, "--to",
                         "reviews/pr.toml")
    assert code == 0, out
    code, out = check(repo)
    assert code == 0, out
    repo.commit("review")
    # an edit that isn't committed doesn't make the record stale: the check works on commits
    edit(repo, "a.py", 5, "not committed")
    code, out = check(repo)
    assert code == 0 and "stale" not in out, out


def test_a_later_line_moved_by_main_is_the_same_change(repo):
    # the same edit at other line numbers (main added lines above it) is the same change
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 15, "changed")
    repo.commit("change")
    review(repo)
    repo.g("checkout", "-q", "main")
    repo.write("a.py", ["new first line", *(repo.d / "a.py").read_text().splitlines()])
    repo.commit("main adds a line at the top\n\n" + DECL)
    repo.g("checkout", "-q", "pr")
    repo.g("merge", "-q", "--no-ff", "-m", "sync", "main")
    code, out = check(repo)
    assert code == 0, out
