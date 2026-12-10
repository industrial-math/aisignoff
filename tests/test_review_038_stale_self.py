"""Nothing but reviews after the review (0.40.0, the maintainer's decision of 10 December 2026, which replaces the stale
comparison of 0.38.0): the review of a change is the last commit of its branch, so that it covers everything. The check
before the merge fails a change with a commit after its "self" record's commit that changes a file outside the review
folder, and names it. A commit that only adds to the review folder may follow, and so may a merge from the base branch
that leaves the change's diff as it was; one that resolves a conflict in a file of the change may not. A further round
is 'attest --clear' and a new 'attest --self', committed together."""
import json
import subprocess

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"
REVIEWER = "GPT Sol (OpenAI), reviews/pr.md"
AGAIN = "'aisignoff attest --clear', then 'aisignoff attest --self …', committed together"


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


def review(r, path=None, findings="none", name="pr", clear=False):
    """The reviewer's record of the change on the current branch, with its report, committed: with CLEAR, in one commit
    with the removal of the branch's earlier records."""
    if clear:
        code, out = r.cli("attest", "--clear")
        assert code == 0, out
    report = f"reviews/{name}.md"
    r.write(report, ["report", findings])
    args = ["attest", "--self", "-a", "A2", "--findings", findings, "--ai-reviewed-by", f"GPT Sol (OpenAI), {report}",
            "--to", f"reviews/{name}.toml"]
    code, out = r.cli(*args, *([path] if path else []))
    assert code == 0, out
    return r.commit("review")


def check(r):
    return r.cli("lint", "--declare-from", r.desc, "--base", "main")


def test_a_commit_with_code_after_the_review_fails(repo):
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.commit("change")
    rev = review(repo)
    code, out = check(repo)
    assert code == 0, out
    edit(repo, "a.py", 3, "pushed after the review")
    repo.write("c.py", ["never reviewed"])
    more = repo.commit("more")
    code, out = check(repo)
    assert code == 1, out
    assert f"reviews/pr.toml is the review of the change at {rev[:12]}" in out, out
    assert f'{more[:12]} "more" after it changes a.py, c.py' in out and AGAIN in out, out
    # report --json shows it with the check's problems
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    assert code == 0 and any("reviews/pr.toml" in p for p in json.loads(out)["pull_request"]["errors"]), out
    # reviewed again: the old record removed and the new one recorded, in one commit, the last of the branch
    review(repo, name="pr-2", clear=True)
    code, out = check(repo)
    assert code == 0, out


def test_every_commit_after_the_review_counts(repo):
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.commit("change")
    review(repo)
    repo.write("c.py", ["one"])
    first = repo.commit("first")
    repo.write("d.py", ["two"])
    repo.commit("second")
    code, out = check(repo)
    assert code == 1 and f'{first[:12]} "first" after it changes c.py (1 more commit after it changes files too)' in out, out


def test_a_whitespace_change_after_the_review_fails(repo):
    # any content after the review: also a change that only touches whitespace, whatever ignore-whitespace says
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.commit("change")
    review(repo)
    edit(repo, "a.py", 2, "changed   ")
    repo.commit("whitespace")
    code, out = check(repo)
    assert code == 1 and '"whitespace" after it changes a.py' in out, out


def test_a_review_only_commit_after_the_review_passes(repo):
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.write("c.py", ["new"])
    repo.commit("change")
    review(repo, path="a.py")
    # a second reviewer's record of another file, and a report: the review folder only
    review(repo, path="c.py", name="second")
    repo.write("reviews/notes.md", ["what the reviewers discussed"])
    repo.commit("a report")
    code, out = check(repo)
    assert code == 0, out


def test_a_path_limited_record_is_judged_over_the_whole_change(repo):
    # the review is the last thing on the branch, whatever it covers
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.write("c.py", ["new"])
    repo.commit("change")
    review(repo, path="a.py")
    repo.write("c.py", ["new", "more"])
    repo.commit("more in c.py")
    code, out = check(repo)
    assert code == 1 and '"more in c.py" after it changes c.py' in out, out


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


def test_a_merge_from_the_base_branch_that_resolves_a_conflict_fails(repo):
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed on the branch")
    repo.commit("change")
    review(repo)
    repo.g("checkout", "-q", "main")
    edit(repo, "a.py", 2, "changed on main")
    repo.commit("main\n\n" + DECL)
    repo.g("checkout", "-q", "pr")
    r = subprocess.run(["git", "-C", str(repo.d), "merge", "-q", "--no-ff", "-m", "sync", "main"], capture_output=True)
    assert r.returncode != 0  # a conflict in a.py
    edit(repo, "a.py", 2, "both, resolved by hand")
    sync = repo.commit("sync")
    code, out = check(repo)
    assert code == 1, out
    assert f'the merge from the base branch {sync[:12]} "sync" after it changes the change\'s diff in a.py' in out, out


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
    # an edit that isn't committed doesn't count: the check works on commits
    edit(repo, "a.py", 5, "not committed")
    code, out = check(repo)
    assert code == 0 and "after it" not in out, out
