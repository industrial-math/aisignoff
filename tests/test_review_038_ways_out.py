"""The ways out of a wrong or unwanted record (0.38.0, the decisions on finding 6 of the contract and findings 3 to 5 of
the core logic in the review of 0.37.0): a revert of a reviewed change keeps its report, which the check's message
says how; a commit on the default branch directly edits or deletes a record file as the rules say; gc says to list a
reformatting commit in the ignore-revs file first."""
import pytest

from aisignoff.project import Project
from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", ["one"])
    r.commit("base\n\n" + DECL)
    (tmp_path / "desc.md").write_text(DECL)
    r.desc = str(tmp_path / "desc.md")
    return r


def reviewed_change(r, findings="minor"):
    """A pull request with its own review, squashed onto main: its landing commit."""
    r.g("checkout", "-q", "-b", "pr")
    r.write("a.py", ["one", "two"])
    r.write("reviews/pr.md", ["report"])
    r.write("reviews/pr.toml", ["[[attestations]]", 'commit = "self"', 'AI-Review = "A2"',
                                'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/pr.md"', f'AI-Review-Findings = "{findings}"'])
    r.commit("change and review")
    r.g("checkout", "-q", "main")
    r.g("merge", "-q", "--squash", "pr")
    return r.commit("Change (#1)\n\n" + DECL)


def levels(r, name):
    res = {x.path: x for x in Project(r.d).results(quiet=True)}[name]
    return [(p.declaration.short(), p.declaration.findings) for p in res.parts for a, b in p.runs
            for _ in range(a, b + 1)]


def test_a_revert_of_a_reviewed_change_says_how_to_keep_the_report(repo):
    landed = reviewed_change(repo)
    repo.g("checkout", "-q", "-b", "revert")
    repo.g("revert", "--no-edit", landed)
    code, out = repo.cli("lint", "--declare-from", repo.desc, "--base", "main")
    assert code == 1 and "the change deletes reviews/pr.md" in out, out
    assert f"to revert a reviewed change, keep its report: git checkout {landed[:12]} -- reviews/pr.md" in out, out
    assert "reviews/pr.toml" not in out  # the record covers no line once its lines are gone: it may go
    repo.g("checkout", landed, "--", "reviews/pr.md")
    repo.commit("keep the report")
    code, out = repo.cli("lint", "--declare-from", repo.desc, "--base", "main")
    assert code == 0, out


def test_a_deletion_without_a_record_says_nothing_about_reverts(repo):
    reviewed_change(repo)
    repo.g("checkout", "-q", "-b", "tidy")
    repo.g("rm", "-q", "reviews/pr.md")
    repo.commit("tidy")
    code, out = repo.cli("lint", "--declare-from", repo.desc, "--base", "main")
    assert code == 1 and "the change deletes reviews/pr.md" in out and "git checkout" not in out, out


def test_a_record_file_edited_on_the_default_branch_keeps_its_commit(repo):
    landed = reviewed_change(repo)
    assert levels(repo, "a.py")[1] == ("G3 H1 A2", "minor")
    # edited in place by a commit made on the default branch directly: the self entry still names the commit that
    # added the file (the pull request's), with what it holds now
    text = (repo.d / "reviews/pr.toml").read_text().replace('"minor"', '"none"')
    (repo.d / "reviews/pr.toml").write_text(text)
    repo.write("b.py", ["b"])
    repo.commit("edit the record in place\n\n" + DECL)
    assert levels(repo, "a.py") == [("G3 H1 A0", None), ("G3 H1 A2", "none")]
    assert levels(repo, "b.py") == [("G3 H1 A0", None)]
    # deleted and added again: recorded anew, by the commit that adds it again, which "self" then names
    repo.g("rm", "-q", "reviews/pr.toml")
    repo.commit("delete it\n\n" + DECL)
    assert levels(repo, "a.py")[1] == ("G3 H1 A0", None)
    (repo.d / "reviews/pr.toml").write_text(text)
    repo.write("c.py", ["c"])
    again = repo.commit("add it again\n\n" + DECL)
    assert levels(repo, "a.py")[1] == ("G3 H1 A0", None)
    assert levels(repo, "c.py") == [("G3 H1 A2", "none")]
    assert again != landed


def test_gc_says_to_list_a_reformatting_commit_first(repo):
    reviewed_change(repo)
    repo.write("a.py", ["ONE", "TWO"])  # every line of the change rewritten: its record covers none
    repo.commit("reformat\n\n" + DECL)
    code, out = repo.cli("gc", "--dry-run")
    assert code == 0 and "would delete reviews/pr.toml" in out, out
    assert "list it there first, then run gc" in out, out
