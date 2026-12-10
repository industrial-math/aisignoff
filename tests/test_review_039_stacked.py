"""Where a "self" record comes from (0.39.0, the decision on the second case of finding 1 of the core logic in the review
of 0.37.0): the check before the merge fails a record whose commit isn't a commit of the change's own line (it came in
with a merge, the merge of a stacked pull request into its base), and a record whose commit changes more than the
review folder (a stacked pull request squashed into its base, a record committed with code). A stacked pull request
landed by rebase can't be told from a review of the whole change: that gap is pinned here, so that a change of it is
deliberate."""
import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"
MERGED_IN = "was made on another branch and merged into this one"
TOGETHER = "was committed together with"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", ["a"])
    r.commit("base\n\n" + DECL)
    (tmp_path / "desc.md").write_text(DECL)
    r.desc = str(tmp_path / "desc.md")
    return r


def review(r, name="pr", update=None, report=None, commit=True):
    """The reviewer's record of the change on the current branch, with its report."""
    report = report or f"reviews/{name}.md"
    r.write(report, ["report"])
    args = ["attest", "--self", "-a", "A2", "--findings", "none", "--ai-reviewed-by", f"GPT Sol (OpenAI), {report}"]
    args += ["--update", update] if update else ["--to", f"reviews/{name}.toml"]
    code, out = r.cli(*args)
    assert code == 0, out
    if commit:
        r.commit("review")
    return out


def check(r, base="main"):
    return r.cli("lint", "--declare-from", r.desc, "--base", base)


def stacked(r):
    """A base pull request (big.py, never reviewed) and a stacked one on it (small.py) with its review, in a commit of
    its own."""
    r.g("checkout", "-q", "-b", "base")
    r.write("big.py", ["never reviewed"])
    r.commit("the base pull request")
    r.g("checkout", "-q", "-b", "stacked")
    r.write("small.py", ["reviewed"])
    r.commit("the stacked pull request")
    review(r, "stacked")
    code, out = check(r, "base")  # its own check, into the base branch: a pull request that declares nothing
    assert code == 0, out
    r.g("checkout", "-q", "base")


def test_a_stacked_pull_request_merged_into_its_base_fails(repo):
    stacked(repo)
    repo.g("merge", "-q", "--no-ff", "-m", "Merge the stacked pull request", "stacked")
    code, out = check(repo)
    assert code == 1 and f"reviews/stacked.toml {MERGED_IN}" in out and "came in with a merge" in out, out
    assert "aisignoff attest --clear" in out, out
    # one problem per record file: the first rule that fails
    assert TOGETHER not in out and "differs since" not in out, out


def test_a_stacked_pull_request_squashed_into_its_base_fails(repo):
    stacked(repo)
    repo.g("merge", "-q", "--squash", "stacked")
    repo.commit("The stacked pull request (#2)")
    code, out = check(repo)
    assert code == 1 and f"reviews/stacked.toml {TOGETHER} small.py" in out, out
    assert "--update last" in out and "aisignoff attest --clear" in out and MERGED_IN not in out, out


def test_a_stacked_pull_request_rebased_onto_its_base_passes(repo):
    # what stays open (docs/limitations.md): the review is a commit of its own on the base branch's line, after the
    # content of both pull requests, as if its reviewer had read the whole change
    stacked(repo)
    repo.g("checkout", "-q", "stacked")
    repo.g("rebase", "-q", "base")
    repo.g("checkout", "-q", "base")
    repo.g("merge", "-q", "--ff-only", "stacked")
    code, out = check(repo)
    assert code == 0, out


def test_a_record_committed_with_code_fails_and_update_puts_it_right(repo):
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    review(repo, commit=False)
    repo.commit("change, and its review")
    code, out = check(repo)
    assert code == 1 and f"reviews/pr.toml {TOGETHER} a.py" in out, out
    # the review recorded again, in a commit of its own
    review(repo, update="last", report="reviews/pr-2.md")
    code, out = check(repo)
    assert code == 0, out


def test_update_puts_a_merged_in_record_right(repo):
    stacked(repo)
    repo.g("merge", "-q", "--no-ff", "-m", "Merge the stacked pull request", "stacked")
    assert check(repo)[0] == 1
    review(repo, "stacked", update="last", report="reviews/stacked-2.md")
    code, out = check(repo)
    assert code == 0, out


def test_a_merge_from_the_default_branch_after_the_review_passes(repo):
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    repo.commit("change")
    review(repo)
    repo.g("checkout", "-q", "main")
    repo.write("m.py", ["main moves on"])
    repo.commit("main\n\n" + DECL)
    repo.g("checkout", "-q", "pr")
    repo.g("merge", "-q", "--no-ff", "-m", "sync", "main")
    code, out = check(repo)
    assert code == 0, out


def test_the_merge_preview_of_ci_passes(repo, tmp_path):
    # a pull request's CI run checks out a merge of the change into the base (refs/pull/N/merge): the record's commit
    # is on the line of its second parent, the change
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    repo.commit("change")
    review(repo)
    repo.g("checkout", "-q", "main")
    repo.write("m.py", ["main moves on"])
    repo.commit("main\n\n" + DECL)
    code, out = repo.pr_check("pr", DECL, tmp_path)
    assert code == 0, out
    # and the merge preview of a stacked pull request merged into its base fails as the branch does
    stacked(repo)
    repo.g("merge", "-q", "--no-ff", "-m", "Merge the stacked pull request", "stacked")
    repo.g("checkout", "-q", "main")
    code, out = repo.pr_check("base", DECL, tmp_path)
    assert code == 1 and MERGED_IN in out, out


def test_a_record_whose_last_change_is_a_merge_fails(repo):
    # a merge that resolves a conflict in the record file is the last commit that changed it: a record is made by a
    # commit of its own
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    repo.commit("change")
    review(repo)
    repo.g("checkout", "-q", "-b", "other", "HEAD~1")
    review(repo, report="reviews/other.md")  # the same record file, with another report
    repo.g("checkout", "-q", "pr")
    assert subprocess_fails(repo, "merge", "-q", "--no-ff", "-m", "merge other", "other")
    # resolved by hand, to content neither side has
    repo.write("reviews/both.md", ["report"])
    repo.write("reviews/pr.toml", ["[[attestations]]", 'commit = "self"', 'AI-Review = "A2"',
                                   'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/both.md"', 'AI-Review-Findings = "none"'])
    repo.commit("merge other")
    code, out = check(repo)
    assert code == 1 and f"reviews/pr.toml {MERGED_IN}" in out and "its last change is the merge" in out, out


def subprocess_fails(r, *args) -> bool:
    import subprocess
    return subprocess.run(["git", "-C", str(r.d), *args], capture_output=True).returncode != 0


def test_attest_self_lists_the_files_its_record_covers(repo):
    repo.g("checkout", "-q", "-b", "pr")
    for n in range(12):
        repo.write(f"f{n:02}.py", ["x"])
    repo.commit("change")
    code, out = repo.cli("attest", "--self", "-a", "A1", "--findings", "none", "--ai-reviewed-by",
                         "GPT Sol (OpenAI), new session", "--to", "reviews/one.toml", "f03.py")
    assert code == 0 and "The record covers f03.py." in out, out
    (repo.d / "reviews/one.toml").unlink()
    out = review(repo, commit=False)
    assert "covers every file of this change against the default branch (12): f00.py, f01.py" in out, out
    assert "f09.py and 2 more" in out and "attest --self PATH" in out, out
    repo.commit("review")
    out = review(repo, update="max", report="reviews/pr-2.md", commit=False)
    assert "covers every file of this change against the default branch (12)" in out, out
