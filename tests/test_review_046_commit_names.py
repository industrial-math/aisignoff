"""A commit's file is named as the commit had it, without a fallback (0.46.0, the maintainer's decision on GPT Astra's
first finding of the review of 0.45.1). 0.45.0 read a path that no file of the commit had as the name now of one of its
files: after further renames, that name can be another file's, and the review moved to code nobody reviewed. An entry
with commit and path whose path isn't a file the commit changed, by its name there, is an error of lint, like an entry
of a commit that isn't on the default branch: in history and before the merge of the review that adds it. It covers no
line."""
import json

from test_reviews_0331 import D0, desc, repo  # noqa: F401

CHANGED = "a file that commit didn't change"


def entry(c, path):
    return ["version = 1", "[[attestations]]", f'commit = "{c}"', f'path = "{path}"', 'AI-Review = "A1"',
            'AI-Reviewed-by = "GPT Sol 6 (OpenAI), new session"', 'AI-Review-Findings = "major"']


def levels(repo, path):
    code, out = repo.cli("report", "--json")
    assert code == 0, out
    f = next(x for x in json.loads(out)["files"] if x["path"] == path)
    return [(p["AI-Review"], p["Findings"]) for p in f["parts"]]


def swapped(repo):
    # GPT Astra's alias.py: red a and blue b in one commit, a renamed to x before the review names "x"
    repo.write("a", ["red"])
    repo.write("b", ["blue"])
    c = repo.commit("two files\n\n" + D0)
    repo.g("mv", "a", "x")
    repo.commit("a to x\n\n" + D0)
    return c


def test_a_landed_entry_with_a_later_name_is_an_error_and_covers_nothing(repo):
    c = swapped(repo)
    repo.write("reviews/r.toml", entry(c, "x"))
    repo.commit("a review with the name now\n\n" + D0)
    code, out = repo.cli("lint")
    assert code == 1 and f"names x, {CHANGED}" in out, out
    assert levels(repo, "x") == [("A0", "F-")]
    # renames after it change nothing: the review never moves to the blue file
    repo.g("mv", "x", "z")
    repo.commit("x to z\n\n" + D0)
    repo.g("mv", "b", "x")
    repo.commit("b to x\n\n" + D0)
    assert levels(repo, "x") == [("A0", "F-")] and levels(repo, "z") == [("A0", "F-")]


def test_the_review_pull_request_that_adds_it_fails(repo, tmp_path):
    c = swapped(repo)
    repo.g("switch", "-qc", "review")
    repo.write("reviews/r.toml", entry(c, "x"))
    repo.commit("a review with the name now")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, ""), "--base", "main")
    assert code == 1 and f"names x, {CHANGED}" in out, out


def test_the_name_in_the_commit_is_followed(repo, tmp_path):
    c = swapped(repo)
    repo.g("switch", "-qc", "review")
    repo.write("reviews/r.toml", entry(c, "a"))
    repo.commit("a review with the name in the commit")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, ""), "--base", "main")
    assert code == 0, out
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "review", "review")
    assert levels(repo, "x") == [("A1", "F2")] and levels(repo, "b") == [("A0", "F-")]
