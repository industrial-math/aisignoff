"""The gate file is a protected setting (0.45.0, the maintainer's decision on GPT Astra's third finding of the review of
0.44.0). A change that adds, changes or deletes .github/aisignoff-gate.toml fails the check before the merge like a
change of any other protected setting, and passes with --allow-protected-change, which checks one thing more: that the
file it leaves can be used with the organisation's default. The change is judged by the base branch's rules either way.
When those can't be used, the check stops for every pull request (exit code 2): no pull request repairs them."""
import pytest

from test_review_038_gate_file import BROKEN, change_gate, gated, landed_broken
from test_reviews_0331 import D0, GATE, desc, repo  # noqa: F401

CATCH_ALL_ONLY = 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n'


def check(repo, tmp_path, *extra, base="main"):
    return repo.cli("lint", "--declare-from", desc(tmp_path), "--base", base, *extra)


# ---------------------------------------------------------------- a change of the gate file is a protected change
@pytest.mark.parametrize("how", ["adds", "changes", "deletes"])
def test_a_change_of_the_gate_file_fails_without_the_option(repo, tmp_path, how):
    if how != "adds":
        gated(repo)
    repo.g("switch", "-qc", "gate")
    if how == "deletes":
        repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    else:
        repo.write(".github/aisignoff-gate.toml", [GATE + "\n# changed\n"])
    repo.commit("gate change")
    code, out = check(repo, tmp_path)
    assert code == 1 and f"the change {how} .github/aisignoff-gate.toml, which only the branch it goes into sets" \
        in out and "--allow-protected-change" in out, out
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 0 and f"{how} .github/aisignoff-gate.toml (allowed by --allow-protected-change)" in out, out


def test_the_merge_preview_fails_too(repo, tmp_path):
    gated(repo)
    change_gate(repo, GATE + "\n# changed\n")
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "preview", "gate")
    code, out = check(repo, tmp_path, "--preview-topic", "gate")
    assert code == 1 and "changes .github/aisignoff-gate.toml" in out, out


def test_an_uncommitted_gate_edit_refuses_the_binding_check(repo, tmp_path):
    # the check works on the change's commits: the work tree is no change of the gate file
    gated(repo)
    repo.g("switch", "-qc", "other")
    repo.write("b.py", ["b"])
    repo.commit("b")
    repo.write(".github/aisignoff-gate.toml", [GATE + "\n# not committed\n"])
    code, out = check(repo, tmp_path)
    assert code == 1 and "clean checkout" in out, out


def test_a_change_that_restores_the_file_changes_nothing(repo, tmp_path):
    # its tip against its merge base: a change made and undone on the branch is no change
    gated(repo)
    change_gate(repo, GATE + "\n# changed\n")
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.commit("undo")
    code, out = check(repo, tmp_path)
    assert code == 0, out


def test_the_base_rules_judge_an_allowed_change(repo, tmp_path):
    # the change drops min-ai for src/, and lands a line there without a review: the base's min-ai still applies
    gated(repo)
    change_gate(repo, GATE.replace('min-ai = "A1"', ""))
    repo.write("src/s.py", ["s"])
    repo.commit("s")
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 1 and "the gate needs at least A1 for src/s.py" in out, out
    assert "Put the maintenance in its own change" in out, out


# ---------------------------------------------------------------- the one check with --allow-protected-change
def test_an_allowed_change_must_leave_rules_that_can_be_used(repo, tmp_path):
    gated(repo)
    change_gate(repo, BROKEN)
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 1 and "the change's .github/aisignoff-gate.toml can't be used" in out and "reviw" in out, out


def test_an_allowed_deletion_without_a_default_passes(repo, tmp_path):
    # no organisation's default: without a file, the built-in rules apply after it
    gated(repo)
    repo.g("switch", "-qc", "drop")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("drop the gate")
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 0, out


# ---------------------------------------------------------------- the base branch's rules can't be used: exit code 2
@pytest.mark.parametrize("allow", [False, True])
@pytest.mark.parametrize("how", ["replaces", "deletes"])
def test_no_pull_request_repairs_a_broken_gate_file(repo, tmp_path, allow, how):
    # removed in 0.45.0: the recovery of 0.38 to 0.44, where a change that replaced or deleted it was judged by its
    # own rules or the built-in ones. The way out is a commit to the default branch
    landed_broken(repo)
    repo.g("switch", "-qc", "repair")
    if how == "deletes":
        repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    else:
        repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.commit("repair")
    code, out = check(repo, tmp_path, *(["--allow-protected-change"] if allow else []))
    assert code == 2 and "reviw" in out and "by a commit to the default branch" in out, out


def test_a_commit_to_the_default_branch_repairs_it(repo, tmp_path):
    landed_broken(repo)
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.commit("repair the gate\n\n" + D0)
    repo.g("switch", "-qc", "other")
    repo.write("b.py", ["b"])
    repo.commit("b")
    code, out = check(repo, tmp_path)
    assert code == 0, out


def test_a_catch_all_gate_file_on_its_own(repo, tmp_path):
    # a file with only the catch-all rules is usable: the smallest gate a maintainer commits
    repo.write(".github/aisignoff-gate.toml", [CATCH_ALL_ONLY])
    repo.commit("gate\n\n" + D0)
    repo.g("switch", "-qc", "other")
    repo.write("b.py", ["b"])
    repo.commit("b")
    assert check(repo, tmp_path)[0] == 0
