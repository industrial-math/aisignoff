"""attest --self asks git what isn't committed, and takes no failed answer for a clean tree (0.64.0). It writes a name as
git has it. A NUL in the review folder of a landed SIGNOFF.toml is refused with its commit."""
import tomllib
from types import SimpleNamespace

import pytest

from aisignoff.cli import _uncommitted
from aisignoff.history import HistoryError
from pr_check import check_pr
from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import proposal

REVIEW = ("-a", "A1", "--findings", "none", "--ai-reviewed-by", "Nova", "--to", "reviews/r.toml")


def attest(r, *paths):
    code, out = r.cli("attest", "--self", *paths, *REVIEW)
    return code, out, (r.d / "reviews/r.toml").exists()


@pytest.mark.parametrize("paths", [("f.py",), ()])
@pytest.mark.parametrize("staged", [False, True])
def test_a_file_named_head_hides_no_change(tmp_path, monkeypatch, paths, staged):
    r = proposal(tmp_path, monkeypatch, HEAD="ref")
    r.write("f.py", ["two"])
    r.commit("edit")
    r.write("f.py", ["three"])
    if staged:
        r.g("add", "f.py")
        r.write("f.py", ["two"])
    code, out, written = attest(r, *paths)
    assert code == 2 and "f.py isn't committed as it is" in out and not written, out
    r.g("restore", "--staged", "--worktree", "f.py")
    assert attest(r, *paths)[::2] == (0, True)
    r.commit("review")
    description = tmp_path / "description"
    description.write_text(DECL)
    assert check_pr(r, description)[0] == 0


def test_a_comparison_that_fails_is_an_error(tmp_path):
    """Here for want of a repository; the command stops with exit code 2 before it writes."""
    with pytest.raises(HistoryError, match="git diff failed"):
        _uncommitted(SimpleNamespace(root=tmp_path), None)


@pytest.mark.parametrize("name", ["a\rb.py", "a\r\nb.py", "a\nb.py"])
def test_a_line_end_in_a_name_is_kept(tmp_path, monkeypatch, name):
    r = proposal(tmp_path, monkeypatch)
    r.write(name, ["two"])
    r.commit("edit")
    for paths in ((), (name,)):
        code, out, _ = attest(r, *paths)
        assert code == 0, out
        record = r.d / "reviews/r.toml"
        assert [e["path"] for e in tomllib.loads(record.read_bytes().decode())["attestations"]] == [name]
        record.unlink()


def test_a_nul_in_a_landed_review_folder_names_its_commit(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write("SIGNOFF.toml", [HIST + '[review]\ndir = "a\\u0000b"'])
    bad = r.commit("a folder no system has\n\n" + DECL)
    r.write("SIGNOFF.toml", [HIST])
    r.write("reviews/r.toml", ["[[attestations]]", f'commit = "{r.g("rev-parse", "HEAD~1")}"', 'AI-Review = "A1"',
                               'AI-Reviewed-by = "Nova"', 'AI-Review-Findings = "none"'])
    good = r.commit("repair\n\n" + DECL)
    code, out = r.cli("lint")
    assert code == 2 and bad in out and "NUL" in out and "ai-reviews-since" in out, out
    r.write("SIGNOFF.toml", [HIST.replace("[history]\n", f'[history]\nai-reviews-since = "{good}"\n')])
    r.commit("reset\n\n" + DECL)
    code, out = r.cli("lint")
    assert code == 0, out
