"""0.58.0: a unit (a symlink, a binary file) whose bytes differ only in whitespace is a changed unit: for the gate,
for the summary of the pull request, for the badge of the commits and for diff, as for the landed lines."""
import json
import os

import pytest

from aisignoff.diff import changed_lines
from test_review_018 import DECL, Repo, no_ci  # noqa: F401
from test_split_checks import GATE, STRICT, check


def put(r, name, content):
    """CONTENT is the target of a symlink (text) or the bytes of a file."""
    path = r.d / name
    path.unlink(missing_ok=True)
    if isinstance(content, str):
        path.symlink_to(content)
    else:
        path.write_bytes(content)


def record(r, name, path):
    r.g("add", "-A")
    r.write(name, ['[[attestations]]', 'commit = "self"', f'path = "{path}"', f'blob = "{r.g("rev-parse", ":" + path)}"',
                   'AI-Review = "A1"', 'AI-Reviewed-by = "Nova, new session"', 'AI-Review-Findings = "none"'])


UNITS = [("foo bar", "foobar", None), ("a\nb c", "a\nbc", None), (b"foo bar\0", b"foobar\0", "a diff\n"),
         (b"x\ny z\0\n", b"x\nyz\0\n", "a diff\n"), (b"foo bar\0", b"foobar\0", None)]


@pytest.fixture(params=UNITS, ids=["symlink", "symlink of two lines", "binary as text", "binary of two lines", "binary"])
def unit(request, tmp_path):
    old, new, attributes = request.param
    d = tmp_path / "project"
    d.mkdir()
    r = Repo(d)
    r.write(GATE, [STRICT])
    if attributes:
        (r.d / ".gitattributes").write_text(attributes)
    put(r, "a", old)
    record(r, "reviews/old.toml", "a")
    r.commit("base\n\n" + DECL)
    r.g("switch", "-qc", "topic")
    put(r, "a", new)
    r.commit("edit")
    return r


def preview(r):
    r.g("checkout", "-q", "--detach", "main")
    r.g("merge", "-q", "--no-ff", "topic", "-m", "merge\n\n" + DECL)
    r.g("update-ref", "refs/remotes/origin/main", "main")


def levels(files):
    return [(f["AI-Review"], f["Findings"]) for f in files if f["path"] == "a"]


def test_the_old_review_is_lost_before_and_after_the_merge(unit):
    r = unit
    check(r, (1, 0))
    preview(r)
    got = check(r, (1, 0), preview=True)
    assert levels(got["candidate"]["report"]["files"]) == [("A0", "F-")]
    assert "needs at least A1 for a" in got["candidate"]["output"]
    r.g("branch", "-f", "main", "HEAD")
    rc, out = r.cli("report", "--json", "--landed")
    assert rc == 0 and levels(json.loads(out)["files"]) == [("A0", "F-")]


def test_its_own_review_counts_in_the_summary_and_the_badge(unit, tmp_path):
    r = unit
    r.write("other", ["no review"])
    r.commit("a second file")
    got = check(r, (1, 0))  # 'other' has no review
    assert got["candidate"]["report"]["pull_request"]["AI-Review"] == "A0"
    r.g("rm", "-q", "other")
    record(r, "reviews/new.toml", "a")
    r.commit("review")
    got = check(r, (0, 0))
    assert got["candidate"]["report"]["pull_request"]["AI-Review"] == "A1"
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--squash", "topic")
    r.commit("land\n\n" + DECL)
    out = tmp_path / "badges"
    assert r.cli("badge", "--commits", "--out", str(out))[0] == 0
    assert "A1" in json.loads((out / "ai-review.json").read_text())["message"]


def test_diff_counts_the_unit(unit):
    total = json.loads(unit.cli("diff", "main", "--json")[1])["total"]
    assert (total["added"], total["removed"]) == (1, 1)


def test_an_edit_that_is_not_committed_counts_too(unit):
    r = unit
    want = r.g("rev-parse", "topic:a")
    r.g("switch", "-q", "main")
    put(r, "a", os.readlink(r.d / "a").replace(" ", "") if (r.d / "a").is_symlink()
        else (r.d / "a").read_bytes().replace(b" ", b""))
    assert changed_lines(r.d, "HEAD", True)[("a", "a")][1] == [1]
    r.g("add", "a")
    assert r.g("rev-parse", ":a") == want
    assert changed_lines(r.d, "HEAD", True)[("a", "a")][1] == [1]


@pytest.mark.parametrize("attributes", [None, "t diff\n", "t -diff\n", "t binary\n"])
def test_text_lines_keep_their_owner(tmp_path, attributes):
    r = Repo(tmp_path)
    if attributes:
        (tmp_path / ".gitattributes").write_text(attributes)
    (tmp_path / "t").write_bytes(b"a b\nc\n")
    r.commit("base\n\n" + DECL)
    (tmp_path / "t").write_bytes(b"ab\nc\n")
    r.commit("edit\n\n" + DECL)
    assert not any(changed_lines(r.d, "HEAD~1", True, tip="HEAD").get(("t", "t"), ()))
    assert changed_lines(r.d, "HEAD~1", False, tip="HEAD")[("t", "t")] == ([1], [1])


def test_the_same_bytes_are_no_change(tmp_path):
    r = Repo(tmp_path)
    put(r, "link", "foo bar")
    put(r, "bin", b"foo bar\0")
    r.commit("base\n\n" + DECL)
    (tmp_path / "link").rename(tmp_path / "link2")
    (tmp_path / "bin").chmod(0o755)
    r.commit("rename and mode\n\n" + DECL)
    got = changed_lines(r.d, "HEAD~1", True, tip="HEAD")
    assert got[("link", "link2")] == ([], []) and got[("bin", "bin")] == ([], [])
    put(r, "bin", b"foobar\0")
    (tmp_path / "bin").chmod(0o644)
    r.commit("mode and bytes\n\n" + DECL)
    assert changed_lines(r.d, "HEAD~1", True, tip="HEAD")[("bin", "bin")] == ([1], [1])


def test_a_renamed_binary_file_with_other_whitespace_is_changed(tmp_path):
    r = Repo(tmp_path)
    (tmp_path / ".gitattributes").write_text("*.bin diff\n")
    body = b"".join(b"line %d of it\n" % n for n in range(60)) + b"\0"
    put(r, "a.bin", body)
    r.commit("base\n\n" + DECL)
    r.g("mv", "a.bin", "b.bin")
    put(r, "b.bin", body.replace(b"of it", b"ofit", 3))
    r.commit("rename\n\n" + DECL)
    assert changed_lines(r.d, "HEAD~1", True, tip="HEAD")[("a.bin", "b.bin")][1] == [1]
