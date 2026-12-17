"""Who names the target where no option does (0.60.0). The guide briefs the rules of the branch that the binding check
selects, never those a topic proposes, and check-pr reads the committed target's default-branch before it guesses."""
import json

import pytest

from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_review_057_target_authority import NO_NAME, TRUNK, advance, new, on_trunk, origin, topic

GATE = ".github/aisignoff-gate.toml"
RULES = ('version = 1\ninherit = false\n[[model]]\nname = "Nova"\ntier = 4\n[[develop]]\npath = "**"\nmin-tier = {tier}\n'
         '[[review]]\npath = "**"\nmin-tier = {tier}\n')


def gate(r, tier):
    r.write(GATE, [RULES.format(tier=tier)])


def guide(r, *args):
    code, out = r.cli("guide", "--role", "review", *args)
    assert code == 0, out
    return out.split("# Reviewing")[0]


def proposes(r, branch="topic"):
    """A topic that names itself the default branch and lowers the gate."""
    r.g("switch", "-qc", "topic")
    r.write("SIGNOFF.toml", [HIST.replace('"main"', f'"{branch}"')])
    gate(r, 0)
    r.commit("propose")


@pytest.fixture
def r(tmp_path):
    r = new(tmp_path)
    gate(r, 3)
    r.base = r.commit("gate\n\n" + DECL)
    return r


@pytest.mark.parametrize("how", ["origin", "event", "setting"])
def test_the_guide_briefs_the_target_and_not_the_proposal(r, tmp_path, monkeypatch, how):
    if how == "origin":
        origin(r, "main")
    if how == "event":
        (tmp_path / "event.json").write_text('{"repository": {"default_branch": "main"}}')
        monkeypatch.setenv("GITHUB_EVENT_PATH", str(tmp_path / "event.json"))
    proposes(r)
    out = guide(r)
    assert f"at `{r.base}`" in out and "min-tier 3" in out and "min-tier 0" not in out, out
    assert "Working-tree differences" in out
    assert "min-tier 3" in guide(r, "--base", "main")


def test_a_guess_that_the_proposal_contradicts_is_a_preview(tmp_path):
    r = new(tmp_path, NO_NAME)
    gate(r, 3)
    r.commit("gate\n\n" + DECL)
    proposes(r)
    out = guide(r)
    assert "Working-tree preview" in out and "main is only a guess" in out and "--base REV" in out, out
    assert "from the working tree preview" in out


def test_two_authorities_that_disagree_are_a_preview(tmp_path):
    r = on_trunk(tmp_path)
    origin(r, "main")
    out = guide(r)
    assert "Working-tree preview" in out and "names main" in out and "names trunk" in out, out


def test_two_names_of_one_commit_do_not_disagree(tmp_path):
    r = new(tmp_path, TRUNK)
    r.g("branch", "trunk")
    origin(r, "main")
    out = guide(r)
    assert "Target base:" in out and "preview" not in out, out


def test_a_known_branch_that_was_not_fetched_is_a_preview(r):
    r.g("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/elsewhere")
    out = guide(r)
    assert "Working-tree preview" in out and "elsewhere" in out and "Fetch" in out, out


def test_the_guide_follows_the_committed_setting(tmp_path):
    r = on_trunk(tmp_path)
    assert f"Target base: `trunk` at `{r.g('rev-parse', 'trunk')}`" in guide(r)
    r.g("branch", "-D", "main")
    assert "Target base: `trunk`" in guide(r)


def test_the_guide_reads_the_target_as_lint_does(r):
    """A symbolic link in the target is refused and not read as its target text."""
    origin(r, "main")
    r.g("switch", "-qc", "topic")
    r.g("switch", "-q", "main")
    (r.d / "SIGNOFF.toml").unlink()
    (r.d / "SIGNOFF.toml").symlink_to("elsewhere")
    r.commit("link")
    origin(r, "main")
    r.g("switch", "-q", "topic")
    assert "must be a regular file" in guide(r)


def check(r, *args, base):
    code, out = r.cli("check-pr", "--base", base, "--topic", "topic", "--declare-from", r.desc, "--author", "Dev", *args)
    result = json.loads(out)
    return (code, result["protection"]["status"]), result["candidate"]["output"], result


def test_check_pr_reads_the_targets_setting(tmp_path):
    r = on_trunk(tmp_path)
    status, out, result = check(r, base="trunk")
    assert status == (0, 0) and result["landing_branch"] == "trunk", out
    assert check(r, base=r.g("rev-parse", "trunk"))[0] == (0, 0)
    advance(r, "trunk")
    status, out, _ = check(r, base="trunk~1")
    assert status == (1, 2) and "the target moved" in out


def test_check_pr_refuses_two_authorities_that_disagree(tmp_path):
    r = on_trunk(tmp_path)
    origin(r, "main")
    status, out, _ = check(r, base="trunk")
    assert status == (2, 2) and "names main" in out and "names trunk" in out and "--landing-branch" in out
    assert check(r, "--landing-branch", "trunk", base="trunk")[0] == (0, 0)


def test_check_pr_never_takes_the_proposals_setting(r):
    proposes(r)
    status, out, _ = check(r, base="main")
    assert status[0] == 1 and "independently selected landing branch" in out


def test_check_pr_still_guesses_last(tmp_path):
    r = new(tmp_path, NO_NAME)
    topic(r)
    status, _, result = check(r, base="main")
    assert status == (0, 0) and result["landing_branch"] == "main"
