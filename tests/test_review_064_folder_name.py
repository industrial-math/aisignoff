"""The name of a checkout's folder may end in a line feed (0.64.0): it is read with it. check-pr can't share the objects
of a repository in such a folder, which git lists in a file of lines, and says so."""
import json

import pytest

from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401


def build(path):
    path.mkdir()
    r = Repo(path, HIST)
    r.write("f.py", ["one"])
    r.commit("baseline\n\n" + DECL)
    r.g("switch", "-qc", "topic")
    r.write("f.py", ["two"])
    r.write("reviews/report.md", ["report"])
    r.commit("edit\n\n" + DECL)
    return r


def check(r):
    desc = r.d.parent / "description"
    desc.write_text(DECL)
    code, out = r.cli("check-pr", "--base", r.g("rev-parse", "main"), "--topic", r.g("rev-parse", "topic"),
                      "--author", "Dev", "--declare-from", str(desc))
    result = json.loads(out)
    return (code, result["protection"]["status"]), result["candidate"]["output"]


def review(r):
    code, out = r.cli("attest", "--self", "f.py", "-a", "A2", "--findings", "none", "--ai-reviewed-by", "Nova",
                      "--report", "reviews/report.md", "--to", "reviews/r.toml")
    assert code == 0, out
    r.commit("review")
    assert r.cli("lint")[0] == 0


@pytest.mark.parametrize("name", ["repo\n", "repo\n\n", "a\nb"])
def test_a_repository_there_gets_a_reason(tmp_path, name):
    r = build(tmp_path / name)
    review(r)
    status, out = check(r)
    assert status == (2, 2) and "path holds a line feed" in out, out


@pytest.mark.parametrize("name", ["tree\n", "tree\n\n", " tree "])
def test_a_work_tree_there_is_checked(tmp_path, name):
    """Its objects are in the folder of the main work tree."""
    r = build(tmp_path / "repo")
    r.g("switch", "-q", "main")
    r.g("worktree", "add", "-q", str(tmp_path / name), "topic")
    r.d = tmp_path / name
    review(r)
    status, out = check(r)
    assert status == (0, 0), out
