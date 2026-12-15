"""An ordinary merge in the topic is checked as committed. A designated preview has two verified parents."""
from test_review_018 import no_ci  # noqa: F401
from test_review_041_self_blobs import DECL, check, edit, repo, review  # noqa: F401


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



def test_a_branch_whose_head_merges_another_branch_is_its_own_tip(repo):
    merged_feature(repo)
    code, out = check(repo)
    assert code == 1 and "reviewed a.py as" in out and "review it again" in out, out


def test_an_unsynced_merge_cannot_pass_as_a_preview(repo):
    merged_feature(repo)
    repo.g("checkout", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "altered preview", "pr")
    edit(repo, "a.py", 4, "preview changes another line")
    repo.g("add", "a.py")
    repo.g("commit", "-q", "--amend", "--no-edit")
    code, out = repo.cli("lint", "--declare-from", repo.desc, "--base", "main", "--preview-topic", "pr")
    assert code == 1 and "preview tree differs" in out, out


def test_a_verified_preview_of_a_topic_merge_still_checks_freshness(repo):
    merged_feature(repo)
    code, out = repo.pr_check("pr", DECL, repo.tmp)
    assert code == 1 and "review it again" in out, out
