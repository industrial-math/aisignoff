"""The binding check reads records from commits and requires a clean tracked checkout."""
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
    assert code == 1 and "clean checkout" in out, out
    repo.g("restore", "reviews/r.toml")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 1 and "the change modifies reviews/r.toml" in out, out


def test_an_uncommitted_modification_of_a_record_refuses_a_binding_check(repo, tmp_path):
    landed_record(repo)
    repo.write("reviews/r.toml", ["# edited, not committed"])
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D2), "--base", "main")
    assert code == 1 and "clean checkout" in out, out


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
