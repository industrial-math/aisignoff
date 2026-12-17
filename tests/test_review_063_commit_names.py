"""A commit is read as a commit, also where a file has its name, and one that can't be read stops the command
(0.63.0). Its message counted as empty before, so the generation it declares was never compared."""
import pytest

from aisignoff.history import HistoryError
from aisignoff.project import Project
from pr_check import check_pr
from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal

G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Me"


def test_a_file_named_after_a_commit_hides_no_generation(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["edit"])
    tip = r.commit("edit\n\n" + DECL)
    description = tmp_path / "body"
    description.write_text(G0)
    for _ in range(2):
        code, out = check_pr(r, description)
        assert code == 1 and "says G3, above the G0 of the pull request" in out, out
        r.write(tip, ["index"])
        r.commit("a file with the name of the commit")


def test_files_named_after_landed_commits(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write(r.g("rev-parse", "HEAD"), ["index"])
    r.write("HEAD", ["index"])
    r.write("f.py", ["edit"])
    sha = r.commit("index\n\n" + DECL)
    for args in (("lint",), ("lint", "--landed"), ("report",), ("badge", "--commits", "--out", str(tmp_path / "badges")),
                 ("attest", "f.py", "-H", "H2", "--reviewed-by", "Dev"), ("correct", sha, "-H", "H2", "--reviewed-by", "Dev")):
        code, out = r.cli(*args)
        assert code == 0, (args, out)
    assert "3 of 3 commits are declared" in r.cli("badge", "--commits", "--out", str(tmp_path / "badges"))[1]


def test_a_commit_without_trailers_is_one_that_declares_nothing(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["edit"])
    tip = r.commit("edit")
    project = Project(r.d)
    project.results(quiet=True)
    assert project.history.commit_pieces(tip) == {}
    with pytest.raises(HistoryError, match="git log failed"):
        project.history.commit_pieces("1" * 40)
