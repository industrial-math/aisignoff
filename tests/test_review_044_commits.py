"""The check before the merge reads the commits, not the work tree (0.44.0, GPT Sol's fourth and Claude Opus's fifth
finding of the review of 0.43.0): the add-only check of the review folder classifies the change's commits (its tip
against its merge base), and a record file that isn't committed, also one that can't be read, doesn't stop the check:
the note that it isn't committed is enough. Plain lint still stops on a record file it can't read. The gate file a
change brings is read from its tip too (test_review_044_gate_rules)."""
from test_reviews_0331 import D0, desc, repo  # noqa: F401

D2 = "AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"
ENTRY = ['[[attestations]]', 'commit = "{sha}"', 'AI-Review = "A1"',
         'AI-Reviewed-by = "Claude Opus 6 (Anthropic), new session"', 'AI-Review-Findings = "none"']


def landed_record(repo):
    repo.write("reviews/r.toml", [line.format(sha=repo.sha) for line in ENTRY])
    repo.commit("a review")
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["b"])
    repo.commit("b\n\n" + D2)


def test_a_committed_modification_of_a_record_fails_whatever_the_work_tree_has(repo, tmp_path):
    landed_record(repo)
    original = (repo.d / "reviews" / "r.toml").read_text()
    repo.write("reviews/r.toml", [line.format(sha=repo.sha) for line in ENTRY[:-1]] + ['AI-Review-Findings = "minor"'])
    repo.commit("modify the record")
    (repo.d / "reviews" / "r.toml").write_text(original)  # the old bytes back, in the work tree only
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 1 and "the change modifies reviews/r.toml" in out, out


def test_an_uncommitted_modification_of_a_record_is_no_change(repo, tmp_path):
    landed_record(repo)
    repo.write("reviews/r.toml", ["# edited, not committed"])
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 0 and "reads it as committed" in out, out


def test_an_untracked_record_file_that_cant_be_read_doesnt_stop_the_check(repo, tmp_path):
    landed_record(repo)
    repo.write("reviews/draft.toml", ["this isn't TOML ["])
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 0 and "reviews/draft.toml isn't committed" in out, out
    # every other command still reads the work tree, and stops on it
    code, out = repo.cli("lint")
    assert code == 2 and "draft.toml" in out, out


def test_a_record_file_committed_broken_still_stops_the_check(repo, tmp_path):
    landed_record(repo)
    repo.write("reviews/draft.toml", ["this isn't TOML ["])
    repo.commit("a broken record")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 2 and "draft.toml" in out, out
