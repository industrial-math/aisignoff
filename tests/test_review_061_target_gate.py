"""A gate that the target branch already has broken isn't the change's (0.61.0): where a pull request doesn't touch the
gate file, the message names the target branch and the maintainers of the gate. It named "the change's" file before.
Who brings or keeps broken rules in a change of the file still reads that it is the change's."""
import os

import pytest

from aisignoff import gate
from pr_check import check_pr, protected
from test_gate import CATCH_ALL
from test_review_038_gate_file import change_gate
from test_review_044_gate_leaves import DEVELOP, REVIEW, org  # noqa: F401
from test_review_045_protected_gate import BROKEN, landed_broken
from test_reviews_0331 import D0, GATE, desc, repo  # noqa: F401

FILE = ".github/aisignoff-gate.toml"
TARGET = "the target branch's gate can't be used"


def plain(repo, name="plain"):
    repo.g("switch", "-qc", name)
    repo.write("b.py", ["b"])
    repo.commit("b")


def assert_targets(code, out, *words):
    assert code == 1 and TARGET in out and "maintainers of the gate" in out, out
    assert "the change's" not in out and "the change deletes" not in out and "the candidate's" not in out, out
    for word in words:
        assert word in out, out


def test_an_untouched_broken_gate_is_the_targets(repo, tmp_path):
    landed_broken(repo)
    plain(repo)
    assert_targets(*check_pr(repo, desc(tmp_path)), FILE, "reviw", f"correct {FILE}")
    # what the message promises: a pull request can repair it, and Protection reports that
    repo.write(FILE, [GATE])
    repo.commit("repair")
    assert protected(repo, desc(tmp_path)) == (0, 1, [FILE])


def test_a_change_of_the_file_that_leaves_it_broken_is_the_changes(repo, tmp_path):
    landed_broken(repo)
    change_gate(repo, BROKEN + "\n# a comment\n", "other")
    code, out = check_pr(repo, desc(tmp_path))
    assert code == 1 and f"the change's {FILE} can't be used" in out and TARGET not in out, out


def test_an_untouched_gate_that_is_no_regular_file(repo, tmp_path):
    (repo.d / ".github").mkdir()
    os.symlink("elsewhere.toml", repo.d / FILE)
    repo.commit("a symbolic link\n\n" + D0)
    plain(repo)
    assert_targets(*check_pr(repo, desc(tmp_path)), "must be a regular file")


def test_a_gate_that_the_change_makes_no_regular_file(repo, tmp_path):
    repo.g("switch", "-qc", "link")
    (repo.d / ".github").mkdir()
    os.symlink("elsewhere.toml", repo.d / FILE)
    repo.commit("a symbolic link")
    code, out = check_pr(repo, desc(tmp_path))
    assert code == 1 and f"the change's {FILE}" in out and "must be a regular file" in out, out


@pytest.mark.parametrize("with_file", [True, False])
def test_a_default_that_lost_a_catch_all(repo, org, tmp_path, with_file):  # noqa: F811
    # the organisation's default changed after the repository's file landed, or there is no file at all
    org.write_text("version = 1\n" + DEVELOP)
    if with_file:
        repo.write(FILE, ["version = 1\n" + DEVELOP])
        repo.commit("gate\n\n" + D0)
    plain(repo)
    words = ("the organisation's", "[[review]]") + (() if with_file else ("correct the organisation's default or add " + FILE,))
    assert_targets(*check_pr(repo, desc(tmp_path)), *words)
    repo.write(FILE, ["version = 1\n" + REVIEW if not with_file else "version = 1\n" + DEVELOP + REVIEW])
    repo.commit("repair")
    gate._org_cache.clear()
    assert protected(repo, desc(tmp_path)) == (0, 1, [FILE])


def test_a_required_default_that_isnt_found(repo, org, tmp_path):  # noqa: F811
    repo.write(FILE, ['version = 1\ninherit = "required"\n' + CATCH_ALL])  # ORG has no file yet: gh answers 404
    repo.commit("gate\n\n" + D0)
    plain(repo)
    assert_targets(*check_pr(repo, desc(tmp_path)), 'inherit = "required"', "can't be found")


def test_adopting_history_with_a_broken_gate_on_the_target(repo, tmp_path):
    # the static target never read its gate file, and the change doesn't touch it
    toml = (repo.d / "SIGNOFF.toml").read_text()
    repo.write("SIGNOFF.toml", ["version = 4"])
    repo.write(FILE, [BROKEN])
    repo.commit("static, with a broken gate")
    repo.g("switch", "-qc", "adopt")
    repo.write("SIGNOFF.toml", [toml])
    repo.commit("adopt history")
    assert_targets(*check_pr(repo, desc(tmp_path)), FILE, "reviw")
