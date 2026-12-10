"""The change's tip (0.43.0, Claude Opus's second finding of the review of 0.42.0): a merge at HEAD is a merge preview
only when its first parent is the base commit the check compares with (what --base names, or the default branch's tip
when the check finds it itself); then the tip is its second parent. Any other HEAD is the tip itself, so an edit made
in a merge of the branch's own is compared with the review like any other commit of the branch."""
from test_review_018 import no_ci  # noqa: F401
from test_review_041_self_blobs import check, edit, repo, review  # noqa: F401


def merged_feature(r):
    """A branch pr cut from main whose head merges a reviewed branch feat, with a line added in the merge."""
    r.g("checkout", "-q", "-b", "feat")
    edit(r, "a.py", 2, "changed")
    r.commit("feature")
    review(r, "a.py")
    r.g("checkout", "-q", "-b", "pr", "main")
    r.g("merge", "-q", "--no-ff", "--no-commit", "feat")
    edit(r, "a.py", 3, "added in the merge")
    r.commit("merge feat, with an edit")


def moved_main(r):
    r.g("checkout", "-q", "main")
    r.write("o.py", ["other"])
    r.commit("main moves\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Dev\n")


def preview(r, base="HEAD^1"):
    r.g("checkout", "-q", "--detach", "main")
    r.g("merge", "-q", "--no-ff", "-m", "Merge preview", "pr")
    return r.cli("lint", "--declare-from", r.desc, "--base", base)


def test_a_branch_whose_head_merges_another_branch_is_its_own_tip(repo):
    merged_feature(repo)
    moved_main(repo)
    repo.g("checkout", "-q", "pr")
    code, out = check(repo)
    assert code == 1 and "reviewed a.py as" in out and "review it again" in out, out


def test_the_merge_preview_compares_the_branchs_head(repo):
    # the preview's first parent is the commit --base names: its second parent, the branch's head, is the tip
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.commit("change")
    review(repo, "a.py")
    moved_main(repo)
    code, out = preview(repo)
    assert code == 0, out
    # the same preview, checked with --base main (the same commit) and without --base (the default branch's tip)
    assert repo.cli("lint", "--declare-from", repo.desc, "--base", "main")[0] == 0
    assert repo.cli("lint", "--declare-from", repo.desc)[0] == 0


def test_the_merge_preview_of_a_branch_whose_head_is_a_merge(repo):
    # the preview's tip is the branch's head, the merge with the edit, which the review didn't see
    merged_feature(repo)
    moved_main(repo)
    code, out = preview(repo)
    assert code == 1 and "review it again" in out, out


def test_a_merge_whose_first_parent_is_an_older_commit_of_the_base_is_the_tip(repo):
    # the base has the merge's first parent, but it isn't the commit the check compares with: no preview
    merged_feature(repo)
    moved_main(repo)
    repo.g("checkout", "-q", "pr")
    from aisignoff.pullrequest import change_tip
    head = repo.g("rev-parse", "HEAD")
    assert change_tip(repo.d, head, "main") == head
    assert change_tip(repo.d, head, "main^") == repo.g("rev-parse", "HEAD^2")
