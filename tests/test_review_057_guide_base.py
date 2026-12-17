"""`guide --base` reads the target's settings whatever the working copy holds."""
import pytest

from aisignoff.cli import main
from test_review_018 import Repo

HISTORY = 'version = 4\n[history]\nenabled = true\n[review]\ndir = "checks"\n'
GATE = """version = 1
inherit = false

[[model]]
name = "Claude Opus 5"
tier = 1

[[develop]]
path = "**"
min-tier = 1

[[review]]
path = "**"
"""


@pytest.fixture
def repo(tmp_path):
    repo = Repo(tmp_path, HISTORY)
    repo.write(".github/aisignoff-gate.toml", GATE.splitlines())
    repo.commit("Add the gate")
    return repo


def briefing(repo, capsys, *args):
    assert main(["--root", str(repo.d), "guide", "--role", "review", *args]) == 0
    return capsys.readouterr().out


@pytest.mark.parametrize("working,note", [
    (None, "The working tree has no `SIGNOFF.toml`."),
    ("version = [\n", "The working tree's `SIGNOFF.toml` doesn't load: "),
    ("version = 4\n", "history disabled there"),
])
def test_a_base_is_read_from_the_commit(repo, capsys, working, note):
    path = repo.d / "SIGNOFF.toml"
    path.unlink()
    if working is not None:
        path.write_text(working)
    out = briefing(repo, capsys, "--base", "HEAD")
    assert "The review folder is `checks/`" in out
    assert "Repository gate: `.github/aisignoff-gate.toml` from base commit" in out
    assert "Claude Opus 5" in out
    assert note in out


def test_an_unchanged_working_copy_adds_no_note(repo, capsys):
    assert "orking tree" not in briefing(repo, capsys, "--base", "HEAD").split("# Reviewing")[0].split("## The gate")[0]


def test_a_target_without_settings_says_so(repo, capsys):
    (repo.d / "SIGNOFF.toml").rename(repo.d / "kept")
    repo.g("rm", "-q", "--cached", "SIGNOFF.toml")
    repo.g("commit", "-qm", "Drop it")
    (repo.d / "kept").rename(repo.d / "SIGNOFF.toml")
    assert "`SIGNOFF.toml` is absent from the target base" in briefing(repo, capsys, "--base", "HEAD")


def test_without_a_base_the_working_copy_still_decides(repo, capsys):
    (repo.d / "SIGNOFF.toml").unlink()
    assert "No `SIGNOFF.toml` here" in briefing(repo, capsys)
