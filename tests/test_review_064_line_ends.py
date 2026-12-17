"""A carriage return is left out only before a line feed (0.64.0): at the end of a last line without one it is part of
the line, in a description and in an ignore-revs file. A checkout's files are read as the committed ones are."""
import os

import pytest

from pr_check import check_pr
from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import proposal

FILE = ".git-blame-ignore-revs"


@pytest.fixture
def r(tmp_path, monkeypatch):
    return proposal(tmp_path, monkeypatch)


def verdict(r, body=DECL.encode()):
    desc = r.d.parent / "description"
    desc.write_bytes(body)
    return check_pr(r, desc)


def land(r):
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--ff-only", "topic")


def edit(r):
    r.write("f.py", ["two"])
    r.commit("edit\n\n" + DECL)


@pytest.mark.parametrize("last", ["Human-Review: H0", "AI-Generation: G0"])
def test_the_last_line_of_a_description(r, last):
    r.write("f.py", ["two"])
    r.commit("edit")
    rest = [line for line in ("AI-Generation: G0", "Reviewed-by: Dev", "Human-Review: H0") if line != last]
    body = "\n".join([*rest, last]).encode()
    for ended in (body, body + b"\n", body + b"\r\n", body.replace(b"\n", b"\r\n")):
        assert verdict(r, ended)[0] == 0, ended
    code, out = verdict(r, body + b"\r")
    assert code == 1 and "0\\r" in out, out


@pytest.mark.parametrize("data", [b"# reformat\r", b"%s\r", b"# reformat\n%s\r", b"\r"])
def test_the_last_line_of_an_ignore_file(r, data):
    (r.d / FILE).write_bytes(data.replace(b"%s", r.g("rev-parse", "main").encode()))
    edit(r)
    code, out = verdict(r)
    assert code == 2 and "carriage return" in out, out
    land(r)
    code, out = r.cli("lint")
    assert code == 2 and "carriage return" in out, out


def test_a_folder_is_no_ignore_file(r):
    """As the committed reader says; one that git has nothing of doesn't exist for it either."""
    (r.d / FILE).mkdir()
    edit(r)
    assert verdict(r)[0] == 0 and r.cli("lint")[0] == 0
    r.write(f"{FILE}/notes", ["notes"])
    code, out = r.cli("lint")
    assert code == 2 and "must be a regular file" in out, out
    r.commit("notes\n\n" + DECL)
    assert verdict(r)[0] == 2
    land(r)
    code, out = r.cli("lint")
    assert code == 2 and "must be a regular file" in out, out


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every file")
def test_an_ignore_file_that_cannot_be_read_is_an_error(r):
    edit(r)
    (r.d / FILE).write_text("# nothing\n")
    (r.d / FILE).chmod(0)
    code, out = r.cli("lint")
    assert code == 2 and f"{FILE} can't be read" in out, out


def test_a_deleted_ignore_file_is_absent(r):
    (r.d / FILE).write_text("# nothing\n")
    edit(r)
    (r.d / FILE).unlink()
    assert r.cli("lint")[0] == 0


def test_the_settings_are_read_from_their_bytes(r):
    text = HIST.encode()
    (r.d / "SIGNOFF.toml").write_bytes(text.replace(b"\n", b"\r"))
    r.commit("old line ends\n\n" + DECL)
    assert verdict(r)[0] == 2
    land(r)
    code, out = r.cli("lint")
    assert code == 2 and "invalid TOML" in out, out


@pytest.mark.parametrize("change", [lambda t: t.replace(b"\n", b"\r\n"), lambda t: t.rstrip(b"\n"),
                                    lambda t: b"\xef\xbb\xbf" + t])
def test_ordinary_settings_stay_valid(r, change):
    (r.d / "SIGNOFF.toml").write_bytes(change(HIST.encode()))
    r.commit("line ends\n\n" + DECL)
    assert verdict(r)[0] == 0
    land(r)
    assert r.cli("lint")[0] == 0
