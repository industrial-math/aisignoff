"""Where the JSON of check-pr begins (0.62.0, contract 6.3): a command line that is wrong in itself ends with exit code
2 and no object; whatever the check itself misses or can't read has both statuses in one."""
import json
import subprocess
import sys

import pytest

from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal


@pytest.fixture
def r(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["two"])
    r.commit("edit")
    (tmp_path / "description").write_text(DECL)
    r.given = {"--base": "main", "--topic": "topic", "--author": "Dev", "--declare-from": str(tmp_path / "description")}
    return r


def run(r, *more, without=None):
    args = [x for k, v in r.given.items() if k != without for x in (k, v)]
    return subprocess.run([sys.executable, "-m", "aisignoff", "check-pr", *args, *more], cwd=r.d, capture_output=True,
                          text=True)


@pytest.mark.parametrize("more", [("--max-files=-1",), ("--max-files", "x"), ("--pr-number", "x"), ("--unknown",),
                                  ("--protect-path",)])
def test_a_usage_error_prints_no_object(r, more):
    done = run(r, *more)
    assert (done.returncode, done.stdout) == (2, "") and "aisignoff" in done.stderr


@pytest.mark.parametrize("option", ["--base", "--topic", "--author", "--declare-from"])
def test_a_missing_input_has_its_object(r, option):
    done = run(r, without=option)
    result = json.loads(done.stdout)
    assert (done.returncode, result["candidate"]["status"], result["protection"]["status"]) == (2, 2, 2)
    assert option in result["candidate"]["output"]


def test_diff_refuses_the_same_description(r):
    path = r.d.parent / "nul"
    path.write_bytes(DECL.encode() + b"\0")
    code, out = r.cli("diff", "main", "--declare-from", str(path), "--author", "Dev")
    assert code == 2 and "NUL byte" in out, out
