"""`guide` reads the target's settings whatever the working copy holds: with --base, and since 0.63.0 without it."""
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


@pytest.mark.parametrize("args", [("--base", "HEAD"), ()], ids=["base", "implicit"])
@pytest.mark.parametrize("working,note", [
    (None, "The working tree has no `SIGNOFF.toml`."),
    ("version = [\n", "The working tree's `SIGNOFF.toml` doesn't load: "),
    ("version = 4\n", "history disabled there"),
])
def test_a_base_is_read_from_the_commit(repo, capsys, working, note, args):
    path = repo.d / "SIGNOFF.toml"
    path.unlink()
    if working is not None:
        path.write_text(working)
    out = briefing(repo, capsys, *args)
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


def test_the_target_that_origin_names_is_read_without_a_base(repo, capsys):
    repo.g("update-ref", "refs/remotes/origin/trunk", "HEAD")
    repo.g("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    (repo.d / "SIGNOFF.toml").unlink()
    out = briefing(repo, capsys)
    assert "Target base: `origin/trunk`" in out and "The working tree has no `SIGNOFF.toml`." in out


def test_a_folder_below_the_root_is_still_told_apart(repo, capsys):
    """The target has no settings there either, so the advice is the working copy's."""
    (repo.d / "src").mkdir()
    assert main(["--root", str(repo.d / "src"), "guide", "--role", "dev"]) == 0
    out = capsys.readouterr().out
    assert "No `SIGNOFF.toml` here: run this command in the repository's root" in out and "absent" not in out


@pytest.mark.parametrize("working,note", [(None, "No `SIGNOFF.toml` here"), ("version = [\n", "`SIGNOFF.toml` doesn't load: ")])
def test_without_a_target_the_working_copy_decides(repo, capsys, working, note):
    repo.g("branch", "-m", "main", "work")
    (repo.d / "SIGNOFF.toml").unlink()
    if working is not None:
        (repo.d / "SIGNOFF.toml").write_text(working)
    out = briefing(repo, capsys)
    assert note in out and "Target base" not in out
