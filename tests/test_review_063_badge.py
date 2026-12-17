"""badge --commits counts what the repository's mode reads, and writes nothing where lint refuses the ignore file
(0.63.0)."""
import json

import pytest

from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import CONFIG, STATIC, proposal

FILE = ".git-blame-ignore-revs"


def badge(r, *more):
    out = r.d.parent / "badges"
    code, text = r.cli("badge", "--commits", "--out", str(out), *more)
    return code, text, {p.name: json.loads(p.read_text())["message"] for p in out.glob("*")} if out.exists() else None


@pytest.mark.parametrize("config,expected", [(HIST, "A0 67% · A1 33%"), (STATIC, "A0 100%"), (None, "A0 100%")],
                         ids=["history", "static", "no file"])
def test_records_count_in_history_mode_only(tmp_path, monkeypatch, config, expected):
    r = proposal(tmp_path, monkeypatch, config or HIST)
    r.g("switch", "-q", "main")
    if config is None:
        (r.d / CONFIG).unlink()
    r.write("f.py", ["edit"])
    r.g("add", "f.py")
    r.write("reviews/r.toml", ["[[attestations]]", 'commit = "self"', 'path = "f.py"', f'blob = "{r.g("hash-object", "f.py")}"',
                               'AI-Review = "A1"', 'AI-Reviewed-by = "Reviewer"', 'AI-Review-Findings = "none"'])
    r.commit("edit with its review\n\n" + DECL)
    code, text, found = badge(r)
    assert code == 0 and found["ai-review.json"] == expected, (text, found)


@pytest.mark.parametrize("entry", ["0" * 40, "main", "# one\rtwo", "abcdef1"])
def test_an_ignore_file_that_lint_refuses_stops_it(tmp_path, monkeypatch, entry):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write(FILE, [entry])
    r.commit("list\n\n" + DECL)
    assert r.cli("lint", "--landed")[0] in (1, 2)
    code, text, found = badge(r)
    assert code == 2 and found is None and FILE in text, text
    # without [history] nothing reads the list
    r.write(CONFIG, [STATIC])
    assert badge(r)[0] == 0


def test_conflicting_levels_are_a_warning_still(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write(FILE, [r.g("rev-parse", "HEAD")])
    r.commit("list\n\nAI-Generation: G3\n" + DECL.replace("G3", "G2"))
    code, text, found = badge(r)
    assert code == 0 and "warning: " in text and "unknown" in found["ai-generation.json"], text
