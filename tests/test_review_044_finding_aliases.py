"""attest --commit --finding with a file's old and new name (0.44.0, GPT Sol's eighth finding of the review of
0.43.0): both name the same file, so the second finding would replace the first without a word. It is a usage error,
checked after the names are resolved."""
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
    assert code == 2 and "names old.txt twice" in out, out
    assert not (repo.d / "reviews" / "r.toml").exists()
    # one name of it is fine
    code, out = repo.cli("attest", "--commit", reviewed, "-a", "A1", "--findings", "none", "--ai-reviewed-by",
                         "Claude Opus 6 (Anthropic), new session", "--to", "reviews/r.toml", "--finding", order[1])
    assert code == 0, out
