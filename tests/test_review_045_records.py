"""Two smaller findings of the review of 0.44.0 (GPT Astra's ninth and tenth). A record file that covers a line can't
be deleted: the check before the merge decides "covers no line" with the same coverage as lint and gc, from where the
record was recorded. The report of an A2 or A3 review is a file the change's commits add or modify: one that is only in
the work tree doesn't count."""
import json

from test_reviews_0331 import D0, desc, repo  # noqa: F401

REVIEW = ["-a", "A1", "--findings", "major", "--ai-reviewed-by", "GPT Sol 6 (OpenAI), new session"]


def levels(repo, path):
    code, out = repo.cli("report", "--json")
    f = next(x for x in json.loads(out)["files"] if x["path"] == path)
    return [(p["AI-Review"], p["Findings"]) for p in f["parts"]]


def test_a_record_that_covers_a_line_cant_be_deleted(repo, tmp_path):
    # Astra's delete_live.sh: renamed, copied back and the copy edited; gc keeps the record, the check kept it too
    repo.write("f.txt", ["red"])
    repo.commit("initial\n\n" + D0)
    assert repo.cli("attest", "f.txt", *REVIEW, "--to", "reviews/red.toml")[0] == 0
    repo.commit("reviewed\n\n" + D0)
    repo.g("mv", "f.txt", "g.txt")
    repo.commit("red to g\n\n" + D0)
    repo.write("f.txt", ["red"])
    repo.commit("copy g into f\n\n" + D0)
    repo.write("f.txt", ["blue"])
    repo.commit("rewrite the copy\n\n" + D0)
    assert levels(repo, "g.txt") == [("A1", "F2")]
    code, out = repo.cli("gc", "--dry-run")
    assert "Every record covers a line" in out, out
    repo.g("switch", "-qc", "drop")
    repo.g("rm", "-q", "reviews/red.toml")
    repo.commit("drop the record")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "the change deletes reviews/red.toml" in out, out


def test_a_report_only_in_the_work_tree_doesnt_count(repo, tmp_path):
    # Astra's local_report.sh: an untracked report made the local check pass
    repo.g("switch", "-qc", "pr")
    repo.write("a.py", ["blue"])
    repo.commit("change")
    code, out = repo.cli("attest", "--self", "-a", "A2", "--findings", "none", "--ai-reviewed-by",
                         "GPT Sol 6 (OpenAI), new session", "--report", "reviews/pr.md", "--to", "reviews/test.toml")
    assert code == 0, out
    repo.commit("record")
    repo.write("reviews/pr.md", ["prose"])
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "reviews/pr.md isn't committed" in out, out
    repo.commit("report")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0, out
