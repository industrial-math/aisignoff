"""attest --commit REV --finding and the files renamed since (0.43.0, GPT Sol's fourth and Claude Opus's third finding of
the review of 0.42.0): the entries are one per file REV changed against its first parent and that exists in REV, by its
name in REV (history follows it through the renames since); --finding takes that name (since 0.45.0 only that one: the
name now of a file REV had under another name is refused, test_review_045_commit_names). A file of REV that gets no
entry (deleted since, or excluded) is named in the output, never left out silently."""
import tomllib

from test_review_018 import no_ci  # noqa: F401
from test_review_041_self_blobs import DECL, edit, levels, repo  # noqa: F401


def landed(r):
    """REV changes a.py and b.py and lands as a merge commit; a.py is renamed to c.py after it, on main."""
    r.g("checkout", "-q", "-b", "pr")
    edit(r, "a.py", 2, "changed")
    r.write("b.py", ["b", "more"])
    r.commit("change")
    r.g("checkout", "-q", "main")
    r.g("merge", "-q", "--no-ff", "-m", "Change (#2)\n\n" + DECL, "pr")
    rev = r.g("rev-parse", "HEAD")
    r.g("mv", "a.py", "c.py")
    r.commit("rename\n\n" + DECL)
    return rev


def attest(r, rev, *finding, to="reviews/r.toml"):
    r.write("reviews/r.md", ["report"])
    return r.cli("attest", "--commit", rev, "-a", "A2", "--findings", "none", "--ai-reviewed-by",
                 "GPT Sol (OpenAI)", "--report", "reviews/r.md", "--to", to, *[f"--finding={f}" for f in finding])


def entries(r, to="reviews/r.toml"):
    return [(e.get("path"), e["AI-Review-Findings"]) for e in tomllib.loads((r.d / to).read_text())["attestations"]]


def test_a_renamed_file_gets_its_entry_by_its_name_in_the_commit(repo):
    rev = landed(repo)
    code, out = attest(repo, rev, "major=b.py")
    assert code == 0, out
    assert entries(repo) == [("a.py", "none"), ("b.py", "major")], out
    repo.commit("review")
    assert repo.cli("lint")[0] == 0
    assert levels(repo, "c.py")[2] == ("A2", "F0") and levels(repo, "b.py")[2] == ("A2", "F2")


def test_finding_takes_the_name_in_the_commit(repo):
    rev = landed(repo)
    code, out = attest(repo, rev, "major=c.py")
    assert code == 2 and "had as a.py" in out, out  # since 0.45.0: the name in the commit only
    code, out = attest(repo, rev, "major=a.py")
    assert code == 0, out
    assert entries(repo) == [("a.py", "major"), ("b.py", "none")], out
    repo.commit("review")
    assert levels(repo, "c.py")[2] == ("A2", "F2")
    code, out = attest(repo, rev, "minor=a.py", to="reviews/r2.toml")
    assert code == 0 and entries(repo, "reviews/r2.toml") == [("a.py", "minor"), ("b.py", "none")], out


def test_a_file_deleted_since_is_named(repo):
    rev = landed(repo)
    repo.g("rm", "-q", "b.py")
    repo.commit("delete b.py\n\n" + DECL)
    code, out = attest(repo, rev, "major=a.py")
    assert code == 0 and entries(repo) == [("a.py", "major")], out
    assert "No entry for b.py" in out, out
    code, out = attest(repo, rev, "major=b.py", to="reviews/r2.toml")
    assert code == 2 and "b.py" in out, out
