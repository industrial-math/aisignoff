"""The pull request mode of lint is gone (0.61.0): check-pr and protect are the one check before the merge. The old
options are usage errors that name the replacement, on lint and on report, whose description belonged to that mode."""
import pytest

from pr_check import check_pr
from test_review_057_target_authority import new, topic


@pytest.fixture
def r(tmp_path):
    r = new(tmp_path)
    topic(r)
    return r


@pytest.mark.parametrize("command,options", [
    ("lint", ["--declare-from", "d.md"]), ("lint", ["--declare-from=d.md"]), ("lint", ["--author", "Dev"]),
    ("lint", ["--base", "main"]), ("lint", ["--preview-topic", "topic"]), ("lint", ["--allow-protected-change"]),
    ("report", ["--declare-from", "d.md"]), ("report", ["--author", "Dev"]), ("report", ["--base", "main"]),
    ("report", ["--json", "--declare-from", "-"])])
def test_the_old_options_name_the_replacement(r, command, options):
    code, out = r.cli(command, *options)
    assert code == 2, out
    option = next(o for o in options if o != "--json").split("=")[0]
    for word in (option, "check-pr", "protect", "/migrating-0x/#to-061"):
        assert word in out, out


@pytest.mark.parametrize("command", ["lint", "report"])
def test_help_lists_them_no_more(r, command):
    code, out = r.cli(command, "--help")
    assert code == 0 and "--declare-from" not in out and "--base" not in out and "--landed" in out, out


def test_plain_lint_stays(r):
    for options in ([], ["--strict"], ["--max-files", "1"], ["--landed"]):
        code, out = r.cli("lint", *options)
        assert code == 0, out


def test_an_unusable_proposed_configuration_says_why(r):
    """Candidate gives its own reason: lint --declare-from gave it, and no other command reads the proposal's commit."""
    r.write("SIGNOFF.toml", ["version = 4", "[history", "enabled = true"])
    r.commit("broken configuration")
    code, out = check_pr(r, r.desc)
    assert code == 2 and "SIGNOFF.toml" in out and "invalid TOML" in out, out
