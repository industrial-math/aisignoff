"""A self entry of a file the default branch renamed or deleted (0.44.0, GPT Sol's first finding of the review of
0.43.0). git lands the edit under the new name, which the entry doesn't name, so the review would cover no line after
the merge: the check before the merge fails the entry, on the branch and in the merge preview alike, and says to take
the default branch in and record the file again. Renames aren't followed. A file that is new in the change is fine."""
from test_reviews_0331 import desc, repo  # noqa: F401

D2 = "AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"
LINES = [f"line {n}" for n in range(1, 9)]


def record(repo, path):
    blob = repo.g("rev-parse", f"HEAD:{path}")
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/r.toml", ["[[attestations]]", 'commit = "self"', f'path = "{path}"', f'blob = "{blob}"',
                                  'AI-Review = "A1"', 'AI-Reviewed-by = "Claude Opus 6 (Anthropic), new session"',
                                  'AI-Review-Findings = "none"'])
    repo.commit("its review")


def reviewed_then_renamed(repo, delete=False):
    repo.write("old.txt", LINES)
    repo.commit("old.txt\n\n" + D2)
    repo.g("switch", "-qc", "pr")
    repo.write("old.txt", LINES[:3] + ["changed"] + LINES[4:])
    repo.commit("change old.txt")
    record(repo, "old.txt")
    repo.g("switch", "-q", "main")
    if delete:
        repo.g("rm", "-q", "old.txt")
    else:
        repo.g("mv", "old.txt", "new.txt")
    repo.commit("rename\n\n" + D2)
    repo.g("switch", "-q", "pr")


def test_a_rename_on_the_default_branch_fails_the_entry(repo, tmp_path):
    reviewed_then_renamed(repo)
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 1 and "the change edits old.txt, which the default branch no longer has" in out, out
    assert "Take the default branch in" in out, out


def test_the_merge_preview_gives_the_same_answer(repo, tmp_path):
    reviewed_then_renamed(repo)
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "preview", "pr")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "HEAD^1")
    assert code == 1 and "the change edits old.txt, which the default branch no longer has" in out, out


def test_a_deletion_on_the_default_branch_fails_it_too(repo, tmp_path):
    reviewed_then_renamed(repo, delete=True)
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 1 and "no longer has" in out, out


def test_recorded_again_under_the_new_name_it_passes(repo, tmp_path):
    reviewed_then_renamed(repo)
    repo.g("merge", "-q", "--no-ff", "-m", "take main in", "main")
    code, out = repo.cli("attest", "--self", "-a", "A1", "--findings", "none", "--ai-reviewed-by",
                         "Claude Opus 6 (Anthropic), new session", "--to", "reviews/r2.toml")
    assert code == 0, out
    repo.commit("recorded again")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 0, out


def test_a_file_that_is_new_in_the_change_is_fine(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("fresh.txt", ["new"])
    repo.commit("a new file")
    record(repo, "fresh.txt")
    repo.g("switch", "-q", "main")
    repo.write("other.txt", ["main moves on"])
    repo.commit("main moves on\n\n" + D2)
    repo.g("switch", "-q", "pr")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 0, out
