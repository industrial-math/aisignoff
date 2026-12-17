"""The default branch is read from full ref names (0.64.0): a local branch named origin/main is another branch than main
as fetched from origin, and neither stands in for the other."""
import json

import pytest

from test_review_018 import DECL, no_ci  # noqa: F401
from test_review_057_target_authority import new, origin
from test_review_060_target import guide

BARE = "version = 4\n[history]\n"  # neither a default branch nor an annotation


@pytest.fixture
def r(tmp_path):
    """origin/main as fetched; a local branch named origin/main with a change of the settings; a topic from there."""
    r = new(tmp_path, BARE)
    origin(r, "main")
    r.base = r.g("rev-parse", "main")
    r.g("switch", "-qc", "origin/main")
    r.write("SIGNOFF.toml", [BARE + "# a local edit"])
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


def test_a_local_branch_named_like_the_remote_one_is_not_the_target(r):
    status, result = check(r, base=r.local)
    assert status == (2, 2) and "is not the tip of origin/main" in result["candidate"]["output"], result
    status, result = check(r, base=r.base)
    assert status == (0, 1) and result["landing_branch"] == "main", result
    assert result["protection"]["changes"] == ["SIGNOFF.toml"]
    assert f"Target base: `origin/main` at `{r.base}`" in guide(r)


def test_the_landing_name_is_ambiguous_then(r):
    for base in (r.local, r.base):
        status, result = check(r, "--landing-branch", "origin/main", base=base)
        assert status == (2, 2) and "--landing-branch origin/main is ambiguous" in result["candidate"]["output"], result
    assert check(r, "--landing-branch", "main", base=r.base)[0] == (0, 1)


def test_a_qualified_name_takes_the_local_branch(r):
    status, result = check(r, "--landing-branch", "refs/heads/origin/main", base=r.local)
    assert status == (0, 0) and result["landing_branch"] == "origin/main", result


def test_lint_checks_the_fetched_tip(r):
    """The local origin/main is behind, and took the place of the tip that is checked out."""
    r.g("switch", "-q", "main")
    r.g("branch", "-f", "origin/main", "main")
    r.write("g", ["undeclared"])
    r.commit("undeclared")
    r.g("update-ref", "refs/remotes/origin/main", "HEAD")
    for args in ((), ("--landed",)):
        code, out = r.cli("lint", *args)
        assert code == 1 and "g" in out, out


@pytest.mark.parametrize("name", ["release/1.x", "origin/main"])
def test_slashes_stay_in_a_fetched_default_branch(tmp_path, name):
    r = new(tmp_path, BARE)
    origin(r, name, r.g("rev-parse", "main"))
    r.g("switch", "-qc", "topic")
    r.write("f", ["edit"])
    r.commit("edit")
    status, result = check(r, base=r.g("rev-parse", "main"))
    assert status == (0, 0) and result["landing_branch"] == name, result


def test_a_tag_does_not_hide_the_checked_out_default_branch(tmp_path):
    """git's short name of HEAD is heads/main then, so that lint took the older origin/main for what has landed."""
    r = new(tmp_path, BARE)
    origin(r, "main")
    r.write("g", ["undeclared"])
    r.commit("undeclared")
    r.g("switch", "-qc", "side", "HEAD~1")
    r.write("h", ["other"])
    r.g("update-ref", "refs/remotes/origin/main", r.commit("moved on\n\n" + DECL))
    r.g("switch", "-q", "main")
    assert r.cli("lint")[0] == 1
    r.g("tag", "main")
    assert r.cli("lint")[0] == 1
