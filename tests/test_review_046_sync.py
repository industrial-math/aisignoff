"""Take the default branch in first (0.46.0, the maintainer's decision on GPT Astra's second and fifth findings of the
review of 0.45.1). Where the default branch and a change touch the same thing, the change does a little extra work:

- a file that the change's merge base has, that the change modifies, deletes or renames, and that the base branch's
  tip doesn't have (the default branch renamed or deleted it since) fails: git would land the edit somewhere else or
  nowhere, and the other checks would judge a file that doesn't land;
- a protected file (the gate file, the ignore-revs file, SIGNOFF.toml when the change alters a protected setting)
  that the change changes and the default branch changed too since the merge base fails: the check validates the
  file at the change's tip, which must be the file that lands.

Both give the same answer on the branch and in the merge preview, and pass once the branch took the default branch in.
"""
import pytest

from test_review_038_gate_file import gated
from test_reviews_0331 import D0, GATE, TOML, desc, repo  # noqa: F401

GONE = "which the default branch no longer has"
BOTH = "and the default branch changed it too since the change started"


def check(repo, tmp_path, *extra, base="main"):
    return repo.cli("lint", "--declare-from", desc(tmp_path), "--base", base, *extra)


def preview(repo, branch="pr"):
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "preview", branch)


def take_main_in(repo, branch="pr"):
    repo.g("switch", "-q", branch)
    repo.g("merge", "-q", "--no-ff", "-m", "take main in", "main")


# ---------------------------------------------------------------- (a) a file the default branch no longer has
@pytest.mark.parametrize("how", ["renames", "deletes"])
def test_an_edit_of_a_file_the_default_branch_renamed_or_deleted_fails(repo, tmp_path, how):
    repo.write("b.py", ["one", "two", "three", "four"])
    repo.commit("b\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["one", "TWO", "three", "four"])
    repo.commit("edit b")
    repo.g("switch", "-q", "main")
    if how == "renames":
        repo.g("mv", "b.py", "c.py")
    else:
        repo.g("rm", "-q", "b.py")
    repo.commit(f"{how} b\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path)
    assert code == 1 and f"the change edits b.py, {GONE}" in out and "Take the default branch in" in out, out
    if how == "renames":
        # git merges the edit into c.py: the merge preview gives the same answer as the branch
        preview(repo)
        code, out = check(repo, tmp_path, base="HEAD^1")
        assert code == 1 and f"the change edits b.py, {GONE}" in out, out
        take_main_in(repo)
        code, out = check(repo, tmp_path)
        assert code == 0 and GONE not in out, out


@pytest.mark.parametrize("how", ["renames", "deletes"])
def test_a_change_that_renames_or_deletes_such_a_file_fails_too(repo, tmp_path, how):
    # the change's own rename is a deletion of the old name: it edits the file too
    repo.write("b.py", ["b"])
    repo.commit("b\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    if how == "renames":
        repo.g("mv", "b.py", "d.py")
    else:
        repo.g("rm", "-q", "b.py")
    repo.commit("the change")
    repo.g("switch", "-q", "main")
    repo.g("mv", "b.py", "c.py")
    repo.commit("rename b\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path)
    assert code == 1 and f"the change edits b.py, {GONE}" in out, out


def test_a_file_the_change_doesnt_touch_is_no_concern(repo, tmp_path):
    repo.write("b.py", ["b"])
    repo.commit("b\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("e.py", ["e"])
    repo.commit("e")
    repo.g("switch", "-q", "main")
    repo.g("mv", "b.py", "c.py")
    repo.commit("rename b\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path)
    assert code == 0 and GONE not in out, out


def test_a_landed_record_in_a_folder_the_default_branch_moved(repo, tmp_path):
    # GPT Astra's fifth finding: the branch edits a landed record while the default branch moves the review folder.
    # It fails; once the branch took the default branch in, the add-only check sees the edit in the new folder, on
    # the branch and in the merge preview
    repo.write("reviews/r.toml", ["version = 1", "[[attestations]]", f'commit = "{repo.sha}"',
                                  'AI-Review = "A1"', 'AI-Reviewed-by = "Claude Opus 6 (Anthropic), new session"',
                                  'AI-Review-Findings = "major"'])
    repo.commit("a review\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    text = (repo.d / "reviews/r.toml").read_text().replace("major", "none")
    (repo.d / "reviews/r.toml").write_text(text)
    repo.commit("rewrite the review")
    repo.g("switch", "-q", "main")
    repo.g("mv", "reviews", "checks")
    repo.write("SIGNOFF.toml", [TOML + '[review]\ndir = "checks"'])
    repo.commit("move the review folder\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path)
    assert code == 1 and f"the change edits reviews/r.toml, {GONE}" in out, out
    preview(repo)
    code, out = check(repo, tmp_path, base="HEAD^1")
    assert code == 1 and f"the change edits reviews/r.toml, {GONE}" in out, out
    take_main_in(repo)
    code, out = check(repo, tmp_path)
    assert code == 1 and "the change modifies checks/r.toml: the review folder (checks/)" in out, out
    assert GONE not in out, out
    preview(repo)
    code, out = check(repo, tmp_path, base="HEAD^1")
    assert code == 1 and "the change modifies checks/r.toml: the review folder (checks/)" in out, out


def test_a_file_renamed_onto_the_gate_files_path_by_the_default_branch(repo, tmp_path):
    # GPT Astra's second finding: the branch edits a file that the default branch then moved to the gate file's path.
    # git would land the edit in the gate file without the option; now the edit fails, and taken in, it is a change
    # of the gate file
    repo.write("gate.toml", [GATE])
    repo.commit("a gate file not yet in place\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("gate.toml", [GATE + "\n# changed"])
    repo.commit("edit it")
    repo.g("switch", "-q", "main")
    (repo.d / ".github").mkdir()
    repo.g("mv", "gate.toml", ".github/aisignoff-gate.toml")
    repo.commit("move it into place\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path)
    assert code == 1 and f"the change edits gate.toml, {GONE}" in out, out
    preview(repo)
    code, out = check(repo, tmp_path, base="HEAD^1")
    assert code == 1 and f"the change edits gate.toml, {GONE}" in out, out
    take_main_in(repo)
    code, out = check(repo, tmp_path)
    assert code == 1 and "the change changes .github/aisignoff-gate.toml, which only the branch it goes into sets" \
        in out, out


# ---------------------------------------------------------------- (b) a protected file both sides changed
def test_a_permitted_gate_change_while_the_default_branch_changed_it_fails(repo, tmp_path):
    # GPT Astra's "concurrent edits": each side narrows another rule; the merge of the two has no catch-all
    gated(repo)
    repo.g("switch", "-qc", "pr")
    repo.write(".github/aisignoff-gate.toml", [GATE + "\n# the change's"])
    repo.commit("gate change")
    repo.g("switch", "-q", "main")
    repo.write(".github/aisignoff-gate.toml", ["# the default branch's", GATE])
    repo.commit("gate change on main\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 1 and f"the change changes .github/aisignoff-gate.toml, {BOTH}" in out, out
    preview(repo)
    code, out = check(repo, tmp_path, "--allow-protected-change", base="HEAD^1")
    assert code == 1 and f"the change changes .github/aisignoff-gate.toml, {BOTH}" in out, out
    take_main_in(repo)
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 0 and BOTH not in out, out


def test_a_protected_setting_while_the_default_branch_changed_signoff_toml(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    (repo.d / "SIGNOFF.toml").write_text('exclude = ["docs/**"]\n' + TOML)
    repo.commit("exclude docs")
    repo.g("switch", "-q", "main")
    (repo.d / "SIGNOFF.toml").write_text(TOML + "# a comment\n")
    repo.commit("a comment\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 1 and f"the change changes SIGNOFF.toml, {BOTH}" in out, out
    take_main_in(repo)
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 0 and BOTH not in out, out


def test_an_ordinary_edit_of_signoff_toml_merges_as_git_does(repo, tmp_path):
    # no protected setting: git's merge of the two edits is the file that lands, as for any other file
    repo.g("switch", "-qc", "pr")
    repo.write("SIGNOFF.toml", [TOML.replace('Reviewed-by = "Jane"', 'Reviewed-by = "Jane Doe"')])
    repo.commit("rename the reviewer")
    repo.g("switch", "-q", "main")
    repo.write("SIGNOFF.toml", ["# a comment", TOML])
    repo.commit("a comment\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path)
    assert BOTH not in out, out


def test_the_ignore_revs_file_both_sides_changed(repo, tmp_path):
    first = repo.sha
    repo.write(".git-blame-ignore-revs", ["# none yet"])
    repo.commit("ignore file\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write(".git-blame-ignore-revs", ["# none yet", first])
    repo.commit("ignore the first commit")
    repo.g("switch", "-q", "main")
    repo.write(".git-blame-ignore-revs", ["# none yet, said the default branch"])
    repo.commit("comment\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 1 and f"the change changes .git-blame-ignore-revs, {BOTH}" in out, out
