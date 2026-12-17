"""One rule for the target of a proposal (0.62.0): the fetched branch of origin where there is one, whether
--landing-branch names the branch or not, and for both authorities that may name it. The guide briefs the same commit."""
import json

import pytest

from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_review_057_target_authority import TRUNK, new, origin
from test_review_060_target import guide


@pytest.fixture
def r(tmp_path):
    """origin/main at B; the local main has a change of the settings that isn't pushed, and the topic starts there."""
    r = new(tmp_path)
    origin(r, "main")
    r.base = r.g("rev-parse", "main")
    r.write("SIGNOFF.toml", [HIST + "\n# not pushed"])
    r.local = r.commit("settings\n\n" + DECL)
    r.g("switch", "-qc", "topic")
    r.write("f", ["edit"])
    r.commit("edit")
    return r


def check(r, *args, base):
    code, out = r.cli("check-pr", "--base", base, "--topic", "topic", "--declare-from", r.desc, "--author", "Dev", *args)
    result = json.loads(out)
    assert code == result["candidate"]["status"]
    return (code, result["protection"]["status"]), result


@pytest.mark.parametrize("named", [(), ("--landing-branch", "main")])
def test_an_unpushed_local_branch_is_never_the_target(r, named):
    for base in (r.local, "main"):
        status, result = check(r, *named, base=base)
        assert status == (2, 2) and "is not the tip of origin/main" in result["candidate"]["output"], result
    status, result = check(r, *named, base=r.base)
    assert status == (0, 1) and result["protection"]["changes"] == ["SIGNOFF.toml"], result


@pytest.mark.parametrize("named", [(), ("--landing-branch", "main")])
def test_a_repository_without_origin_keeps_its_local_branch(r, named):
    r.g("update-ref", "-d", "refs/remotes/origin/main")
    r.g("symbolic-ref", "-d", "refs/remotes/origin/HEAD")
    assert check(r, *named, base="main")[0] == (0, 0)


def test_the_guide_names_the_target_that_the_check_binds_to(r):
    for branch in ("topic", "main"):  # also where the default branch is checked out
        r.g("switch", "-q", branch)
        out = guide(r)
        assert f"Target base: `origin/main` at `{r.base}`" in out, out
    r.g("update-ref", "-d", "refs/remotes/origin/main")
    r.g("symbolic-ref", "-d", "refs/remotes/origin/HEAD")
    assert f"Target base: `main` at `{r.local}`" in guide(r)


@pytest.fixture
def renamed(tmp_path):
    """origin's default branch is trunk, and the settings of the target still name main, which has moved on."""
    r = new(tmp_path)
    r.base = r.g("rev-parse", "main")
    origin(r, "trunk", r.base)
    r.write("g", ["more"])
    r.g("update-ref", "refs/remotes/origin/main", r.commit("advance\n\n" + DECL))
    r.g("switch", "-qc", "topic", r.base)
    r.write("SIGNOFF.toml", [TRUNK])
    r.commit("name trunk")
    return r


def test_a_stale_local_branch_hides_no_disagreement(renamed):
    r = renamed
    for at in (r.base, None):
        r.g("branch", "-f", "main", at) if at else r.g("branch", "-D", "main")
        status, result = check(r, base=r.base)
        assert status == (2, 2) and "names trunk" in result["candidate"]["output"], result
        assert "The target is unknown" in guide(r)
        assert check(r, "--landing-branch", "trunk", base=r.base)[0] == (0, 1)


def test_two_names_of_one_fetched_commit_still_agree(renamed):
    r = renamed
    r.g("update-ref", "refs/remotes/origin/main", r.base)  # the local main is ahead, and has no say
    status, result = check(r, base=r.base)
    assert status == (0, 1) and result["landing_branch"] == "trunk", result
    assert f"Target base: `origin/trunk` at `{r.base}`" in guide(r)
