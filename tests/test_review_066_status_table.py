"""The table of both statuses of check-pr (contract 6.8), one case per row that no other test names, and the rule for
the added lines of an ignored commit (contract 5.1)."""
import json

import pytest

from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import CONFIG, STATIC, check, proposal

BROKEN = HIST + '[unknown]\nkey = 1\n'


@pytest.mark.parametrize("target,candidate,expected", [(HIST, BROKEN, (2, 1)), (STATIC, BROKEN, (2, 2)),
                                                       (BROKEN, HIST, (2, 2)), (BROKEN, BROKEN, (2, 2))])
def test_a_configuration_that_cant_be_read(tmp_path, monkeypatch, target, candidate, expected):
    r = proposal(tmp_path, monkeypatch, target)
    r.write(CONFIG, [candidate])
    r.write("g.py", ["new"])
    r.commit("change the configuration")
    check(r, expected)


@pytest.mark.parametrize("path,line,status", [("reviews/bad.toml", "not toml =", 2), (".git-blame-ignore-revs", "abcd", 2),
                                             (".git-blame-ignore-revs", "main", 1)])
def test_an_input_that_only_the_candidate_reads(tmp_path, monkeypatch, path, line, status):
    r = proposal(tmp_path, monkeypatch, **{path: line})
    r.write("g.py", ["new"])
    r.commit("change code only")
    check(r, (status, 0))


def test_a_dirty_proposal_is_refused_before_its_configuration_is_read(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write(CONFIG, [BROKEN])
    r.commit("break the configuration")
    r.write("f.py", ["edited"])
    check(r, (1, 2))


def test_an_unusable_description_counts_before_a_dirty_proposal(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["edited"])
    check(r, (2, 2), body=DECL + "\0")


def test_an_ignored_commit_keeps_the_line_it_added(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{"x.py": "a = 1\nb = 2"})
    r.write("x.py", ["a  =  1", "b  =  2", "c = 3"])
    r.commit("reformat\n\nAI-Generation: G2\nAssisted-by: M\nHuman-Review: H0\n")
    r.write(".git-blame-ignore-revs", [r.g("rev-parse", "HEAD")])
    r.commit("ignore it\n\n" + DECL)
    files = json.loads(r.cli("report", "--json", "--landed")[1])["files"]
    parts = next(f for f in files if f["path"] == "x.py")["parts"]
    assert [(p["AI-Generation"], p["runs"]) for p in parts] == [("G3", [[1, 2]]), ("G2", [[3, 3]])]
