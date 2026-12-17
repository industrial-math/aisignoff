"""check-pr reports a missing or unusable input (2) before a refusal of the proposal (1), also when the proposal is
stale or dirty (0.57.0, contract 6.8): a caller that reads 1 as "sync the topic" must not get it for broken CI input."""
import json
import subprocess
import sys

import pytest

from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal


@pytest.fixture(params=["stale", "dirty"])
def r(request, tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["two"])
    r.commit("edit")
    if request.param == "stale":
        r.g("switch", "-q", "main")
        r.write("g", ["advance"])
        r.commit("advance")
        r.g("switch", "-q", "topic")
    else:
        r.write("f.py", ["uncommitted"])
    r.desc = tmp_path / "description"
    r.desc.write_text(DECL)
    return r


def check(r, *args, topic="topic", desc=None):
    code, out = r.cli("check-pr", "--base", "main", "--topic", topic, "--declare-from", str(desc or r.desc),
                      "--author", "Dev", *args)
    result = json.loads(out)
    assert code == result["candidate"]["status"]
    return (code, result["protection"]["status"]), result["candidate"]["output"]


def test_a_readable_proposal_is_refused(r):
    assert check(r)[0] == (1, 2)


def test_a_missing_description_comes_first(r, tmp_path):
    status, out = check(r, desc=tmp_path / "missing")
    assert status == (2, 2) and "cannot read" in out, out


def test_a_description_that_is_no_text_comes_first(r):
    r.desc.write_bytes(b"AI-Generation: G0\n\xff\n")
    status, out = check(r)
    assert status == (2, 2) and "cannot read" in out, out


def test_unknown_revisions_come_first(r):
    for args, topic in (((), "unknown"), (("--preview-topic", "unknown"), "topic")):
        status, out = check(r, *args, topic=topic)
        assert status == (2, 2) and "unknown" in out, out


def test_protection_inputs_stay_separate(r, monkeypatch):
    monkeypatch.setenv("GIT_HOST", "../invalid")
    status, out = check(r, "--protect-path", "../invalid")
    assert status == (1, 2) and "GIT_HOST" not in out, out


def test_standard_input_is_read_once(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["two"])
    r.commit("edit")
    done = subprocess.run([sys.executable, "-m", "aisignoff", "check-pr", "--base", "main", "--topic", "topic",
                           "--declare-from", "-", "--author", "Dev"], cwd=r.d, input=DECL, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout


def test_text_that_is_no_utf8_fails_both(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["two"])
    r.commit("edit")
    r.desc = tmp_path / "description"
    r.desc.write_bytes(b"\xff")
    assert check(r)[0] == (2, 2)  # (2, 0) before 0.60.0: a stale proposal gave (2, 2) for the same body
