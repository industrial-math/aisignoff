"""The gate's recovery is narrowed (0.43.0, Claude Opus's first and GPT Sol's third finding of the review of 0.42.0).
Only the repository's own gate file on the base branch that can't be used is recovered from, and whether a change
replaces or deletes it is the change's: the file at its merge base with the base branch against the file at its tip,
not the base's tip against the work tree. A branch that forked before the file broke and doesn't touch it is stopped
like every other pull request (exit code 2), on the branch as in the merge preview. A change whose replacement can't be
used either fails (exit code 1) and says what is wrong with its file. inherit = "required" with a default that isn't
found stops every check (test_review_041_gate_recovery)."""
from test_review_038_gate_file import landed_broken
from test_reviews_0331 import D0, GATE, desc, repo  # noqa: F401


def forked_before_the_break(repo):
    """A branch "app" that forked while the gate file was valid and changes only app.py; main breaks the file after."""
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.commit("gate\n\n" + D0)
    repo.g("switch", "-qc", "app")
    repo.write("app.py", ["app"])
    repo.commit("app")
    repo.g("switch", "-q", "main")
    landed_broken(repo)
    repo.g("switch", "-q", "app")


def test_a_branch_that_forked_before_the_break_is_no_deletion(repo, tmp_path):
    forked_before_the_break(repo)
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and "reviw" in out and "deletes" not in out and "replaces" not in out, out


def test_its_merge_preview_stops_too(repo, tmp_path):
    forked_before_the_break(repo)
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "preview", "app")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "HEAD^1")
    assert code == 2 and "reviw" in out, out


def test_a_branch_that_forked_before_the_break_and_deletes_the_file_is_a_deletion(repo, tmp_path):
    forked_before_the_break(repo)
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("delete the gate file")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0 and "deletes its .github/aisignoff-gate.toml" in out, out


def test_a_deletion_that_isnt_committed_doesnt_count(repo, tmp_path):
    # the check works on commits: the work tree without the file is no change of it
    landed_broken(repo)
    repo.g("switch", "-qc", "other")
    repo.write("b.py", ["b"])
    repo.commit("b")
    (repo.d / ".github" / "aisignoff-gate.toml").unlink()
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and "reviw" in out, out


def test_a_replacement_that_cant_be_used_names_its_own_problem(repo, tmp_path):
    landed_broken(repo)
    repo.g("switch", "-qc", "repair")
    repo.write(".github/aisignoff-gate.toml", [GATE.replace("version = 1", "version = 2")])
    repo.commit("a gate file of a newer format")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "needs a newer aisignoff" in out and "can't be used either" in out, out
