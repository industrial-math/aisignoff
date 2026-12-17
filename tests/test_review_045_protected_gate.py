"""The gate file is a protected setting (0.45.0, the maintainer's decision on GPT Astra's third finding of the review of
0.44.0). Since 0.61.0 Protection reports a change that adds, changes or deletes .github/aisignoff-gate.toml, and
Candidate judges the proposal by the file it leaves, which must be usable with the organisation's default. So a pull
request can repair a gate file that landed broken."""
import pytest

from pr_check import check_pr, protected
from test_review_038_gate_file import BROKEN, change_gate, gated, landed_broken
from test_reviews_0331 import D0, GATE, desc, repo  # noqa: F401

CATCH_ALL_ONLY = 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n'


def check(repo, tmp_path, **given):
    return check_pr(repo, desc(tmp_path), **given)


# ---------------------------------------------------------------- a change of the gate file is a protected change
@pytest.mark.parametrize("how", ["adds", "changes", "deletes"])
def test_protection_reports_a_change_of_the_gate_file(repo, tmp_path, how):
    if how != "adds":
        gated(repo)
    repo.g("switch", "-qc", "gate")
    if how == "deletes":
        repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    else:
        repo.write(".github/aisignoff-gate.toml", [GATE + "\n# changed\n"])
    repo.commit("gate change")
    assert protected(repo, desc(tmp_path)) == (0, 1, [".github/aisignoff-gate.toml"])


def test_protection_reports_it_on_the_merge_preview_too(repo, tmp_path):
    gated(repo)
    change_gate(repo, GATE + "\n# changed\n")
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "preview", "gate")
    assert protected(repo, desc(tmp_path), preview="gate") == (0, 1, [".github/aisignoff-gate.toml"])


def test_an_uncommitted_gate_edit_refuses_the_check(repo, tmp_path):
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
    assert protected(repo, desc(tmp_path)) == (0, 0, [])


def test_the_proposals_rules_judge_its_lines(repo, tmp_path):
    # the change drops min-ai for src/, and lands a line there without a review: its lower minimum applies
    gated(repo)
    change_gate(repo, GATE.replace('min-ai = "A1"', ""))
    repo.write("src/s.py", ["s"])
    repo.commit("s")
    assert protected(repo, desc(tmp_path)) == (0, 1, [".github/aisignoff-gate.toml"])


# ---------------------------------------------------------------- the rules it leaves
def test_a_change_must_leave_rules_that_can_be_used(repo, tmp_path):
    gated(repo)
    change_gate(repo, BROKEN)
    code, out = check(repo, tmp_path)
    assert code == 1 and "the change's .github/aisignoff-gate.toml can't be used" in out and "reviw" in out, out


def test_a_deletion_without_a_default_passes(repo, tmp_path):
    # no organisation's default: without a file, the built-in rules apply after it
    gated(repo)
    repo.g("switch", "-qc", "drop")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("drop the gate")
    code, out = check(repo, tmp_path)
    assert code == 0, out


# ---------------------------------------------------------------- the rules of the default branch can't be used
@pytest.mark.parametrize("how", ["replaces", "deletes"])
def test_a_pull_request_repairs_a_broken_gate_file(repo, tmp_path, how):
    landed_broken(repo)
    repo.g("switch", "-qc", "repair")
    if how == "deletes":
        repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    else:
        repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.commit("repair")
    assert protected(repo, desc(tmp_path)) == (0, 1, [".github/aisignoff-gate.toml"])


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
