"""attest --commit --finding with a file's old and new name (0.44.0, GPT Sol's eighth finding of the review of
0.43.0): both named the same file, so the second finding would replace the first without a word. Since 0.45.0 a file of
a commit has one name, the commit's (test_review_045_commit_names): the name now of a file the commit had under another
name is refused, and the message names the commit's."""
import pytest

from test_reviews_0331 import desc, repo  # noqa: F401

D2 = "AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"


@pytest.mark.parametrize("order", [("major=old.txt", "minor=new.txt"), ("minor=new.txt", "major=old.txt")])
def test_an_old_and_a_new_name_together_are_refused(repo, order):
    repo.write("old.txt", ["original"])
    repo.commit("base\n\n" + D2)
    repo.write("old.txt", ["original", "reviewed"])
    reviewed = repo.commit("reviewed\n\n" + D2)
    repo.g("mv", "old.txt", "new.txt")
    repo.commit("renamed\n\n" + D2)
    args = [x for f in order for x in ("--finding", f)]
    code, out = repo.cli("attest", "--commit", reviewed, "-a", "A1", "--findings", "none", "--ai-reviewed-by",
                         "Claude Opus 6 (Anthropic), new session", "--to", "reviews/r.toml", *args)
    assert code == 2 and "new.txt" in out and "had as old.txt" in out, out
    assert not (repo.d / "reviews" / "r.toml").exists()
    # the commit's name of it is fine
    code, out = repo.cli("attest", "--commit", reviewed, "-a", "A1", "--findings", "none", "--ai-reviewed-by",
                         "Claude Opus 6 (Anthropic), new session", "--to", "reviews/r.toml", "--finding",
                         "major=old.txt")
    assert code == 0, out
