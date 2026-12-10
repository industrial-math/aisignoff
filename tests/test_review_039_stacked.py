"""Stacked pull requests and the review at the tip (0.40.0, the maintainer's decision of 10 December 2026, which replaces
the first-parent rule of 0.39.0): the review of a change is the last commit of its branch and holds the review and
nothing else. A stacked branch landed into the change before the final review, by a merge commit, a squash or a rebase,
is covered by that review; landed after it, its merge brings content after the review, and its squash commits a record
together with code. A stacked branch whose own review is its last commit, rebased (or fast-forwarded) into the change,
leaves that review at the tip: it passes, as the declaration that the review covers the whole change."""
import subprocess

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"
TOGETHER = "was committed together with"
AGAIN = "'aisignoff attest --clear', then 'aisignoff attest --self …', committed together"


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


def review(r, name="pr", clear=False, commit=True):
    """The reviewer's record of the change on the current branch, with its report: with CLEAR, after removing the
    branch's earlier records, so that the removal and the new record are one commit."""
    if clear:
        code, out = r.cli("attest", "--clear")
        assert code == 0, out
    report = f"reviews/{name}.md"
    r.write(report, ["report"])
    code, out = r.cli("attest", "--self", "-a", "A2", "--findings", "none", "--ai-reviewed-by",
                      f"GPT Sol (OpenAI), {report}", "--to", f"reviews/{name}.toml")
    assert code == 0, out
    if commit:
        r.commit(f"review {name}")
    return out


def check(r, base="main"):
    return r.cli("lint", "--declare-from", r.desc, "--base", base)


def land(r, how, branch="stacked", into="base"):
    """Land BRANCH into INTO: by a merge commit, a squash commit, or by rebasing it onto INTO (a fast-forward then)."""
    r.g("checkout", "-q", into)
    if how == "merge":
        r.g("merge", "-q", "--no-ff", "-m", "Merge the stacked pull request", branch)
    elif how == "squash":
        r.g("merge", "-q", "--squash", branch)
        r.commit("The stacked pull request (#2)")
    else:
        r.g("checkout", "-q", branch)
        r.g("rebase", "-q", into)
        r.g("checkout", "-q", into)
        r.g("merge", "-q", "--ff-only", branch)
    return r.g("rev-parse", "HEAD")


def stacked(r, reviewed_base=False):
    """A base pull request (big.py) and a stacked one on it (small.py) with its review, in a commit of its own; with
    REVIEWED_BASE, the base pull request is reviewed first, and the stacked one branches off after that review (its
    reviewer then clears it: one review of each target). The base pull request goes on after the stacked one branched
    off, unless it is reviewed."""
    r.g("checkout", "-q", "-b", "base")
    r.write("big.py", ["big"])
    r.commit("the base pull request")
    if reviewed_base:
        review(r, "base")
    r.g("checkout", "-q", "-b", "stacked")
    r.write("small.py", ["small"])
    r.commit("the stacked pull request")
    review(r, "stacked", clear=reviewed_base)
    code, out = check(r, "base")  # its own check, into the base branch: a pull request that declares nothing
    assert code == 0, out
    if not reviewed_base:
        r.g("checkout", "-q", "base")
        r.write("more.py", ["more"])
        r.commit("the base pull request goes on")


@pytest.mark.parametrize("how", ["merge", "squash", "rebase"])
def test_a_stack_landed_before_the_final_review_is_covered_by_it(repo, how):
    stacked(repo)
    land(repo, how)
    # merged or squashed, the stacked review isn't the last commit holding only a review; rebased, it is (the declared
    # case, below)
    assert check(repo)[0] == (0 if how == "rebase" else 1)
    review(repo, "base", clear=True)
    code, out = check(repo)
    assert code == 0, out


def test_a_stack_merged_after_the_review_fails(repo):
    stacked(repo, reviewed_base=True)
    merge = land(repo, "merge")
    code, out = check(repo)
    assert code == 1, out
    assert f'{merge[:12]} "Merge the stacked pull request" after it changes small.py' in out and AGAIN in out, out


def test_a_stack_squashed_after_the_review_fails(repo):
    stacked(repo, reviewed_base=True)
    squash = land(repo, "squash")
    code, out = check(repo)
    assert code == 1, out
    assert f'reviews/stacked.toml {TOGETHER} small.py ({squash[:12]} "The stacked pull request (#2)")' in out, out


def test_a_stack_rebased_after_the_review_with_its_review_at_the_tip_passes(repo):
    # the declared case (docs/limitations.md): the stacked branch's review is its last commit, so after a rebase or a
    # fast-forward it is the last commit of the change, and it declares the whole change reviewed. Its reviewer saw
    # the whole change against the default branch ('attest --self' lists those files); one who read only the stacked
    # branch's own diff names its files
    stacked(repo, reviewed_base=True)
    land(repo, "rebase")
    code, out = check(repo)
    assert code == 0, out


def test_a_stack_rebased_after_the_review_that_keeps_both_reviews_fails(repo):
    # the stacked branch left the base's review as it was: two reviews of the change, and content after the first
    stacked(repo)
    repo.g("checkout", "-q", "base")
    review(repo, "base")
    land(repo, "rebase")
    code, out = check(repo)
    assert code == 1 and "review the same target" in out, out
    assert 'reviews/base.toml is the review of the change at' in out and "after it changes small.py" in out, out


def test_a_record_committed_with_code_fails_and_a_new_record_puts_it_right(repo):
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    review(repo, commit=False)
    rev = repo.commit("change, and its review")
    code, out = check(repo)
    assert code == 1 and f'reviews/pr.toml {TOGETHER} a.py ({rev[:12]} "change, and its review")' in out, out
    assert AGAIN in out, out
    # the review recorded again, in a commit of its own
    review(repo, "pr-2", clear=True)
    code, out = check(repo)
    assert code == 0, out


def test_the_merge_preview_of_ci_passes(repo, tmp_path):
    # a pull request's CI run checks out a merge of the change into the base (refs/pull/N/merge): the change's tip is
    # that merge's second parent
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    repo.commit("change")
    review(repo)
    repo.g("checkout", "-q", "main")
    repo.write("m.py", ["main moves on"])
    repo.commit("main\n\n" + DECL)
    code, out = repo.pr_check("pr", DECL, tmp_path)
    assert code == 0, out
    # and the merge preview of a change with content after its review fails as the branch does
    repo.g("checkout", "-q", "pr")
    repo.write("c.py", ["after the review"])
    repo.commit("after the review")
    repo.g("checkout", "-q", "main")
    code, out = repo.pr_check("pr", DECL, tmp_path)
    assert code == 1 and '"after the review" after it changes c.py' in out, out


def test_a_record_whose_last_change_is_a_merge_fails(repo):
    # a merge that resolves a conflict in the record file is the last commit that changed it: a record is made by a
    # commit of its own
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    repo.commit("change")
    review(repo)
    repo.g("checkout", "-q", "-b", "other", "HEAD~1")
    repo.write("reviews/pr.toml", ["[[attestations]]", 'commit = "self"', 'AI-Review = "A1"',
                                   'AI-Reviewed-by = "GPT Sol (OpenAI), new session"', 'AI-Review-Findings = "none"'])
    repo.commit("another record in the same file")
    repo.g("checkout", "-q", "pr")
    r = subprocess.run(["git", "-C", str(repo.d), "merge", "-q", "--no-ff", "-m", "merge other", "other"],
                       capture_output=True)
    assert r.returncode != 0
    # resolved by hand, to content neither side has
    repo.write("reviews/both.md", ["report"])
    repo.write("reviews/pr.toml", ["[[attestations]]", 'commit = "self"', 'AI-Review = "A2"',
                                   'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/both.md"', 'AI-Review-Findings = "none"'])
    merge = repo.commit("merge other")
    code, out = check(repo)
    assert code == 1 and f'reviews/pr.toml was last changed by the merge {merge[:12]} "merge other"' in out, out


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
    assert "as the last commit of the pull request's branch" in out, out
