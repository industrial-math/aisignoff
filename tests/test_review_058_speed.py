"""0.58.0: check-pr reads the comparison once, not once per new review entry: its changed files, the exact moves of the
review folder and the trees the entries are compared with. Every entry is still judged on its own."""
import re
from collections import Counter

import pytest

from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import CONFIG, MOVED, check, proposal


def entries(r, files, level, report=None):
    r.g("add", "-A")
    return [f'[[attestations]]\ncommit = "self"\npath = "{f}"\nblob = "{r.g("rev-parse", ":" + f)}"\n'
            f'AI-Review = "{level}"\nAI-Reviewed-by = "Nova"\nAI-Review-Findings = "none"\n'
            + (f'AI-Review-Report = "{report}"\n' if report else "") for f in files]


def git_calls(tmp_path, monkeypatch, n, level, move):
    r = proposal(tmp_path, monkeypatch, **{"reviews/base.md": "an earlier report"})
    folder = "reviews"
    if move:
        folder = "checks"
        r.g("mv", "reviews", "checks")
        r.write(CONFIG, [MOVED])
        r.commit("move the folder")
    files = [f"d/{i}" for i in range(n)]
    for f in files:
        r.write(f, [f])
    r.write(f"{folder}/new.md", ["report"])
    r.write(f"{folder}/new.toml", entries(r, files, level, f"{folder}/new.md" if level == "A2" else None))
    r.commit("files and their review")
    trace = tmp_path / "trace"
    monkeypatch.setenv("GIT_TRACE", str(trace))
    got = check(r, (0, int(move)))
    monkeypatch.delenv("GIT_TRACE")
    assert got["candidate"]["report"]["pull_request"]["AI-Review"] == level
    return Counter(re.findall(r"built-in: git (\S+)", trace.read_text()))


@pytest.mark.parametrize("move", [False, True], ids=["", "with a folder move"])
@pytest.mark.parametrize("level", ["A1", "A2"])
def test_the_comparison_is_read_once_for_all_entries(tmp_path, monkeypatch, level, move):
    few, many = [], []
    for n, out in ((2, few), (12, many)):
        (tmp_path / str(n)).mkdir()
        out.append(git_calls(tmp_path / str(n), monkeypatch, n, level, move))
    # what is read of the comparison as a whole. Each file has its own blame, and each A2 its own look at the report
    for command in ("diff", "log", "show", *(["ls-tree", "rev-parse"] if level == "A1" else [])):
        assert few[0][command] == many[0][command], (command, few, many)


def test_every_entry_is_judged_on_its_own(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{"reviews/base.md": "an earlier report"})
    r.g("mv", "reviews", "checks")
    r.write(CONFIG, [MOVED])
    r.commit("move the folder")
    for f in "abcd":
        r.write(f, [f])
    r.write("checks/new.md", ["report"])
    good, = entries(r, ["a"], "A2", "checks/new.md")
    moved, = entries(r, ["b"], "A2", "checks/base.md")  # a report that only moved is no new one
    stale, gone = entries(r, ["c", "d"], "A1")
    r.write("checks/new.toml", [good, moved, stale, gone, gone.replace('"d"', '"f.py"')])
    r.write("c", ["edited after its review"])
    r.g("rm", "-qf", "d")
    r.commit("files and their review")
    out = check(r, (1, 1))["candidate"]["output"]
    assert "entry 1" not in out
    assert "entry 2: the review report checks/base.md isn't part of this change" in out
    assert "entry 3 reviewed c as" in out
    assert "entry 4 reviewed d, and the change doesn't have it" in out
    assert "entry 5 reviewed f.py, and the change doesn't change it" in out


def test_an_entry_that_names_a_folder_is_still_told(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("d/a", ["a"])
    entry, = entries(r, ["d/a"], "A1")
    r.write("reviews/new.toml", [entry.replace('"d/a"', '"d"')])
    r.commit("edit")
    assert "names d, which is not a file" in check(r, (1, 0))["candidate"]["output"]
