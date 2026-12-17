"""Which branch a proposal lands on (contract 4.4.3): the one that origin or the CI event names, else the one the
committed target configures, else a guess. A wrong default branch must never change what the check compares."""
import pytest

from pr_check import check_pr
from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401

TRUNK = HIST.replace('"main"', '"trunk"')
NO_NAME = HIST.replace('default-branch = "main"\n', "")


def new(tmp_path, config=HIST):
    d = tmp_path / "project"
    d.mkdir()
    r = Repo(d, config)
    r.write("f", ["a"])
    r.commit("base\n\n" + DECL)
    (tmp_path / "description").write_text(DECL)
    r.desc = str(tmp_path / "description")
    return r


def topic(r, name="topic", line="b"):
    r.g("switch", "-qc", name)
    r.write("f", [line])
    r.commit("edit")


def advance(r, branch):
    current = r.g("branch", "--show-current")
    r.g("switch", "-q", branch)
    r.write("g", ["advance"])
    r.commit("advance\n\n" + DECL)
    r.g("switch", "-q", current)


def check(r, base, **given):
    return check_pr(r, r.desc, base=base, **given)


def origin(r, name, at=None):
    """origin with NAME as its default branch, as a clone has it."""
    r.g("update-ref", f"refs/remotes/origin/{name}", at or name)
    r.g("symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{name}")


def on_trunk(tmp_path):
    """A local repository whose SIGNOFF.toml names trunk, with an old branch main."""
    r = new(tmp_path, TRUNK)
    r.g("switch", "-qc", "trunk")
    r.write("f", ["a", "b"])
    r.commit("on trunk\n\n" + DECL)
    topic(r)
    return r


def test_the_targets_setting_comes_before_a_local_main(tmp_path):
    r = on_trunk(tmp_path)
    code, out = check(r, "trunk")
    assert code == 0, out
    code, out = check(r, "trunk", preview="does-not-exist")
    assert code == 2 and "does-not-exist" in out, out
    advance(r, "trunk")
    code, out = check(r, "trunk")
    assert code == 1 and "the topic does not contain its current tip" in out, out


def test_the_lines_are_declared_against_the_configured_target(tmp_path):
    r = on_trunk(tmp_path)
    (tmp_path / "description").write_text("nothing declared\n")
    code, out = check(r, "trunk")
    assert code == 1 and "declares nothing" in out, out


def test_the_proposal_never_names_the_target(tmp_path):
    r = new(tmp_path)
    topic(r)
    r.g("branch", "other")
    r.write("SIGNOFF.toml", [HIST.replace('"main"', '"other"')])
    r.commit("name another branch")
    code, out = check(r, "main")
    assert code == 1 and "independently selected landing branch" in out, out
    advance(r, "main")
    code, out = check(r, "main")
    assert code == 1, out


def test_an_adoption_never_names_the_target(tmp_path):
    r = new(tmp_path)
    r.g("rm", "-q", "SIGNOFF.toml")
    r.commit("no configuration yet")
    r.g("branch", "other")
    r.g("switch", "-qc", "topic")
    r.write("SIGNOFF.toml", [HIST.replace('"main"', '"other"')])
    r.commit("adopt")
    code, out = check(r, "main")
    assert code == 1 and "independently selected landing branch" in out, out


def test_a_guess_never_selects_another_branch(tmp_path):
    r = new(tmp_path, NO_NAME)
    r.g("switch", "-qc", "trunk")
    r.write("g", ["on trunk"])
    r.commit("on trunk\n\n" + DECL)
    topic(r)
    code, out = check(r, "trunk")
    assert code == 2 and "independently selected landing branch" in out, out
    origin(r, "trunk")
    code, out = check(r, "trunk")
    assert code == 0, out


def test_a_guess_that_contains_the_base_still_binds(tmp_path):
    r = new(tmp_path, NO_NAME)
    topic(r)
    assert check(r, "main")[0] == 0
    advance(r, "main")
    code, out = check(r, "main")
    assert code == 1 and "the target moved" in out, out


@pytest.mark.parametrize("how", ["origin", "event"])
def test_two_authorities_that_disagree_refuse(tmp_path, monkeypatch, how):
    r = on_trunk(tmp_path)
    if how == "origin":
        origin(r, "main")
    else:
        (tmp_path / "event.json").write_text('{"repository": {"default_branch": "main"}}')
        monkeypatch.setenv("GITHUB_EVENT_PATH", str(tmp_path / "event.json"))
    code, out = check(r, "trunk")
    assert code == 2 and "names main" in out and "names trunk" in out, out


def test_the_known_branch_binds_though_the_setting_drifted(tmp_path):
    r = new(tmp_path, TRUNK)
    r.g("branch", "trunk")
    advance(r, "main")
    origin(r, "main")
    topic(r)
    landing = ("--landing-branch", "main")  # origin and the target's setting disagree: the caller selects
    assert check(r, "main")[0] == 2
    code, out = check_pr(r, r.desc, *landing)
    assert code == 1 and "independently selected landing branch" in out, out  # the candidate still names trunk
    r.write("SIGNOFF.toml", [HIST])
    r.commit("correct the setting")
    (tmp_path / "description").write_text("nothing declared\n")
    code, out = check_pr(r, r.desc, *landing)
    assert code == 1 and "declares nothing" in out, out


def test_a_known_branch_that_was_not_fetched_is_not_replaced(tmp_path):
    r = on_trunk(tmp_path)
    r.g("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/elsewhere")
    code, out = check(r, "trunk")
    assert code == 2 and "names elsewhere" in out, out


def test_an_attached_preview_binds_to_the_configured_branch(tmp_path):
    r = on_trunk(tmp_path)
    r.g("update-ref", "refs/remotes/origin/trunk", "trunk")
    r.g("switch", "-q", "trunk")
    r.g("merge", "-q", "--no-ff", "-m", "preview", "topic")
    code, out = check(r, "origin/trunk", preview="topic")
    assert code == 0, out
    code, out = check(r, "origin/trunk", preview="trunk")
    assert code == 1 and "parents don't match" in out, out
