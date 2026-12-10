"""attest --clear (0.39.0): removes, in the work tree, the record files of the review folder that the branch's start point
(its merge base with the default branch) doesn't have, for a further round of review (0.40.0: committed together with the
new record) or a record the check before the merge refuses. Never on the default branch; reports and the records of the
start point stay."""
import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", ["a"])
    r.commit("base\n\n" + DECL)
    # a landed review, of the default branch
    sha = r.g("rev-parse", "HEAD")
    r.write("reviews/landed.md", ["report"])
    code, out = r.cli("attest", "--commit", sha, "-a", "A1", "--findings", "none", "--ai-reviewed-by",
                      "GPT Sol (OpenAI), reviews/landed.md", "--to", "reviews/landed.toml")
    assert code == 0, out
    r.commit("a review")
    (tmp_path / "desc.md").write_text(DECL)
    r.desc = str(tmp_path / "desc.md")
    return r


def attest(r, name, *more, level="A2"):
    r.write(f"reviews/{name}.md", ["report"])
    code, out = r.cli("attest", "--self", "-a", level, "--findings", "none", "--ai-reviewed-by",
                      f"GPT Sol (OpenAI), reviews/{name}.md", "--to", f"reviews/{name}.toml", *more)
    assert code == 0, out


def branch_with_two_records(r):
    r.g("checkout", "-q", "-b", "pr")
    r.write("a.py", ["a", "b"])
    r.write("c.py", ["c"])
    r.commit("change")
    attest(r, "first", "a.py")
    r.commit("review of a.py")
    attest(r, "second", "c.py", level="A3")
    r.commit("review of c.py")


def test_clear_removes_the_branchs_records_and_keeps_the_rest(repo):
    branch_with_two_records(repo)
    code, out = repo.cli("attest", "--clear")
    assert code == 0, out
    assert "reviews/first.toml, reviews/second.toml" in out and "Commit the removal together with" in out, out
    assert "reviews/first.md, reviews/second.md" in out and "landed.md" not in out, out
    assert not (repo.d / "reviews/first.toml").exists() and not (repo.d / "reviews/second.toml").exists()
    # the landed record and every report stay; nothing is staged
    for name in ("landed.toml", "landed.md", "first.md", "second.md"):
        assert (repo.d / "reviews" / name).exists(), name
    assert repo.g("diff", "--cached", "--name-only") == ""
    # a new round, shallower than the A3 one, recorded anew: the check passes
    repo.commit("remove the reviews of this branch")
    attest(repo, "third", level="A1")
    repo.commit("a new review")
    code, out = repo.cli("lint", "--declare-from", repo.desc, "--base", "main")
    assert code == 0, out


def test_clear_removes_a_record_that_isnt_committed_yet(repo):
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    repo.commit("change")
    attest(repo, "first")
    code, out = repo.cli("attest", "--clear")
    assert code == 0 and "reviews/first.toml" in out and not (repo.d / "reviews/first.toml").exists(), out


def test_clear_keeps_a_record_of_the_start_point_changed_on_the_branch(repo):
    repo.g("checkout", "-q", "-b", "pr")
    text = (repo.d / "reviews/landed.toml").read_text()
    (repo.d / "reviews/landed.toml").write_text(text + "# changed\n")
    repo.commit("change a landed record (which the check before the merge refuses)")
    code, out = repo.cli("attest", "--clear")
    assert code == 0 and "nothing to remove" in out, out
    assert (repo.d / "reviews/landed.toml").read_text().endswith("# changed\n")


def test_clear_is_refused_on_the_default_branch(repo):
    code, out = repo.cli("attest", "--clear")
    assert code == 2 and "default branch" in out and "ai-reviews-since" in out, out
    assert (repo.d / "reviews/landed.toml").exists()
    # also at an older commit of it
    repo.g("checkout", "-q", "--detach", "HEAD~1")
    code, out = repo.cli("attest", "--clear")
    assert code == 2 and "default branch" in out, out


def test_clear_is_refused_without_a_default_branch(repo):
    repo.g("checkout", "-q", "-b", "pr")
    repo.g("branch", "-q", "-m", "main", "trunk")  # default-branch = "main" names no branch now
    code, out = repo.cli("attest", "--clear")
    assert code == 2, out
    assert (repo.d / "reviews/landed.toml").exists()


@pytest.mark.parametrize("more", [["--self"], ["-a", "A1"], ["a.py"], ["--to", "reviews/x.toml"],
                                  ["--at", "HEAD"], ["--findings", "none"], ["-H", "H1"]])
def test_clear_goes_alone(repo, more):
    branch_with_two_records(repo)
    code, out = repo.cli("attest", "--clear", *more)
    assert code == 2 and "takes no other option" in out, out
    assert (repo.d / "reviews/first.toml").exists()


def test_clear_with_nothing_to_remove(repo):
    repo.g("checkout", "-q", "-b", "pr")
    repo.write("a.py", ["a", "b"])
    repo.commit("change")
    code, out = repo.cli("attest", "--clear")
    assert code == 0 and "nothing to remove" in out, out
