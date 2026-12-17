"""Lines that git traces to a file the change deletes take one blame of this file, however many they are (0.63.0)."""
import pytest

from pr_check import pr_report
from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal


def blames(tmp_path, monkeypatch, lines):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write("f", range(lines))
    sha = r.commit("f\n\n" + DECL.replace("H1", "H2"))
    r.g("switch", "-q", "topic")
    r.g("merge", "-q", "--ff-only", "main")
    r.g("mv", "f", "a")
    r.write("b", range(lines))
    r.commit("rename and copy")
    r.commit("another")
    description = tmp_path / "body"
    description.write_text(DECL)
    trace = tmp_path / "trace"
    monkeypatch.setenv("GIT_TRACE", str(trace))
    report = pr_report(r, description)
    monkeypatch.delenv("GIT_TRACE")
    levels = {f["path"]: {p["Human-Review"] for p in f["parts"]} for f in report["files"]}
    assert levels["a"] == levels["b"] == {"H2"}, sha  # both keep the lines of f
    return trace.read_text().count("built-in: git blame ")


@pytest.mark.parametrize("lines", [10, 100])
def test_the_calls_do_not_grow_with_the_lines(tmp_path, monkeypatch, lines):
    assert 0 < blames(tmp_path, monkeypatch, lines) <= 4
