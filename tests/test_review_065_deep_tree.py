"""report --tree and --html refuse a path that is too deep for a nested tree, and the flat reports list it (0.65.0)."""
import json
import subprocess

import pytest

from aisignoff.visualize import MAX_FOLDERS
from test_review_018 import DECL, Repo, no_ci  # noqa: F401


def project(tmp_path, folders, split=False):
    """A file below so many folders; SPLIT: a file in each of them, so that the tree merges none."""
    d = tmp_path / "project"
    d.mkdir()
    r = Repo(d)
    subprocess.run(["mkdir", "-p", "x/" * folders], cwd=d, check=True)  # Path.mkdir recurses itself
    (d / ("x/" * folders + "f")).write_text("one\n")
    for n in range(folders if split else 0):
        r.write("x/" * n + "g", ["one"])
    r.commit("deep\n\n" + DECL)
    return r


def reports(tmp_path):
    page = str(tmp_path / "page.html")
    return page, [("--tree",), ("--tree", "--json"), ("--tree", "--markdown"), ("--tree", "--files"), ("--html", page),
                  ("--html", page, "--with-source", "--since", "HEAD")]


@pytest.mark.parametrize("folders", [MAX_FOLDERS + 1, 1010])
def test_a_path_that_is_too_deep_is_refused(tmp_path, folders):
    r = project(tmp_path, folders)
    assert r.cli("lint")[0] == 0
    page, options = reports(tmp_path)
    for args in options:
        code, out = r.cli("report", *args)
        assert code == 2 and f"is {folders} folders deep" in out and len(out) < 400, (args, out)
    assert not (tmp_path / "page.html").exists()
    assert r.cli("report")[0] == 0
    code, out = r.cli("report", "--json")
    assert code == 0 and "x/" * folders + "f" in [f["path"] for f in json.loads(out)["files"]]
    subprocess.run(["rm", "-rf", "x"], cwd=r.d, check=True)  # so does pytest's clean-up


def test_the_deepest_tree_is_shown(tmp_path):
    r = project(tmp_path, MAX_FOLDERS, split=True)
    _, options = reports(tmp_path)
    for args in options:
        code, out = r.cli("report", *args)
        assert code == 0, (args, out[-500:])
    node = json.loads(r.cli("report", "--tree", "--json")[1])
    for _ in range(MAX_FOLDERS):
        node = node["children"][0]
    assert node["children"][0]["path"] == "x/" * MAX_FOLDERS + "f"
