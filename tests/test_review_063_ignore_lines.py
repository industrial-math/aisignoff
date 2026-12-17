"""An ignore-revs file is read in one way for the target, the candidate and a checkout (0.63.0): a line feed ends a
line, a carriage return before it is left out, and any other carriage return makes the file unusable."""
import pytest

from pr_check import check_pr
from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal

FILE = ".git-blame-ignore-revs"
REFUSED = "carriage return inside the line"


def verdict(r, preview=None):
    desc = r.d.parent / "description"
    desc.write_text(DECL)
    return check_pr(r, desc, **({"preview": preview} if preview else {}))


def put(r, data: bytes):
    (r.d / FILE).write_bytes(data)


def landed(tmp_path, monkeypatch):
    """(a project, the commit that landed a reformatting), with the topic checked out."""
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write("f.py", ["one "])
    sha = r.commit("format\n\n" + DECL)
    r.g("switch", "-q", "topic")
    r.g("merge", "-q", "--ff-only", "main")
    return r, sha


def test_preview_and_clone_agree(tmp_path, monkeypatch):
    """The entry is the topic's own commit, which a squash merge leaves behind: a checkout read it as a line of its
    own, and the check as a part of the comment."""
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["edit"])
    tip = r.commit("edit")
    put(r, f"# formatting\r{tip}\n".encode())
    r.commit("list formatting")
    r.g("switch", "-q", "--detach", "main")
    r.g("merge", "-q", "--no-ff", "topic", "-m", "preview\n\n" + DECL)
    code, out = verdict(r, preview="topic")
    assert code == 2 and REFUSED in out and f"{FILE} line 1" in out, out
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--squash", "topic")
    r.commit("squash\n\n" + DECL)
    code, out = r.cli("lint", "--landed")
    assert code == 2 and REFUSED in out, out


@pytest.mark.parametrize("data", [b"%s\r# comment\n", b"# one\r# two\n", b"%s\r\r\n", b"\r%s\n"])
def test_every_reader_refuses_a_bare_carriage_return(tmp_path, monkeypatch, data):
    r, sha = landed(tmp_path, monkeypatch)
    put(r, data.replace(b"%s", sha.encode()))
    r.commit("list")
    for code, out in (verdict(r), r.cli("lint"), r.cli("report")):
        assert code == 2 and REFUSED in out, out


@pytest.mark.parametrize("data", [b"# formatting\r\n%s\r\n", b"# formatting\n%s\n", b"%s # formatting\r\n", b"%s"])
def test_ordinary_line_ends_are_read_alike(tmp_path, monkeypatch, data):
    r, sha = landed(tmp_path, monkeypatch)
    put(r, data.replace(b"%s", sha.encode()))
    r.commit("list")
    assert verdict(r)[0] == 0
    assert r.cli("lint")[0] == 0
    put(r, data.replace(b"%s", b"0" * 40))
    r.commit("list nothing")
    for code, out in (verdict(r), r.cli("lint")):
        assert code == 1 and "is not a commit of this repository" in out, out


def test_a_pull_request_can_repair_the_targets_file(tmp_path, monkeypatch):
    r, sha = landed(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    put(r, f"# formatting\r{sha}\r".encode())
    r.commit("a broken list\n\n" + DECL)
    r.g("switch", "-q", "topic")
    r.g("merge", "-q", "--ff-only", "main")
    put(r, f"# formatting\n{sha}\n".encode())
    r.commit("repair it")
    code, out = verdict(r)
    assert code == 0, out
