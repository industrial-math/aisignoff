"""A description that is missing, no UTF-8 text or has a NUL byte (0.62.0) is a shared input error of check-pr: 2/2,
whatever the state of the proposal, with the name the caller gave (0.60.0). protect compares the trees and reads no
description."""
import json
import subprocess
import sys

import pytest

from test_review_018 import no_ci  # noqa: F401
from test_split_checks import proposal


@pytest.fixture(params=["synced", "stale"])
def r(request, tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["two"])
    r.write(".github/workflows/test.yml", ["name: check"])
    r.commit("edit")
    r.synced = request.param == "synced"
    if not r.synced:
        r.g("switch", "-q", "main")
        r.write("g", ["advance"])
        r.commit("advance")
        r.g("switch", "-q", "topic")
    return r


@pytest.mark.parametrize("source,body", [("file", None), *((s, b) for s in ("file", "stdin") for b in (
    b"", b"\xff\n", b"AI-Generation: G0\n\xff\n", b"Summary\0\n\nAI-Generation: G0\n"))])
def test_an_unusable_description_fails_both(r, tmp_path, source, body):
    desc = tmp_path / "pull request.md"
    if body is not None:
        desc.write_bytes(body)
    done = subprocess.run([sys.executable, "-m", "aisignoff", "check-pr", "--base", "main", "--topic", "topic",
                           "--author", "Dev", "--declare-from", "-" if source == "stdin" else str(desc)],
                          cwd=r.d, input=body or b"", capture_output=True)
    result = json.loads(done.stdout)
    status = (result["candidate"]["status"], result["protection"]["status"])
    assert done.returncode == status[0]
    if body == b"":  # readable, so it is judged: it declares nothing
        assert status == ((1, 1) if r.synced else (1, 2))
        return
    assert status == (2, 2)
    name = "standard input" if source == "stdin" else str(desc)
    for out in (result["candidate"]["output"], result["protection"]["output"]):
        assert out.startswith(f"cannot read {name}: ") and "aisignoff-description-" not in out, out
    if r.synced:  # what the trees show is still there to read
        assert [e["path"] for e in result["protection"]["observed"]["entries"]] == [".github/workflows/test.yml"]
        assert result["description_sha256"] is None


def test_protect_needs_no_description(r):
    assert r.cli("protect", "--base", "main")[0] == 1
