"""Content binds to a single first-parent file sequence and compares exact line origins."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from test_reviews_0331 import D0, desc, repo  # noqa: F401

REVIEW = ("-a", "A1", "--findings", "major", "--ai-reviewed-by", "Reviewer")


def attest(repo, path, *options):
    code, out = repo.cli("attest", path, *options, *REVIEW, "--to", "reviews/content.toml")
    assert code == 0, out
    repo.commit("record contents\n\n" + D0)


def levels(repo, path, *root):
    code, out = repo.cli(*root, "report", "--json", "--landed")
    assert code == 0, out
    file = next(f for f in json.loads(out)["files"] if f["path"] == path)
    return {n: (p["Human-Review"], p["AI-Review"], p["Findings"])
            for p in file["parts"] for lo, hi in p["runs"] for n in range(lo, hi + 1)}


def record(repo, path, blob):
    repo.write("reviews/content.toml", ["[[attestations]]", f'path = "{path}"', f'blob = "{blob}"',
                                       'AI-Review = "A1"', 'AI-Reviewed-by = "Reviewer"',
                                       'AI-Review-Findings = "major"'])
    repo.commit("legacy content review\n\n" + D0)


@pytest.mark.parametrize("squash", [False, True])
def test_side_only_bytes_give_no_credit_after_merge_or_squash(repo, squash):
    base = [str(n) for n in range(1, 9)]
    repo.write("a", base)
    repo.commit("eight lines\n\n" + D0)
    repo.g("switch", "-qc", "topic")
    topic = ["1", "two", *base[2:]]
    repo.write("a", topic)
    checked = repo.commit("topic line two")
    repo.g("switch", "-q", "main")
    repo.write("a", [*base[:6], "seven", "8"])
    repo.commit("main line seven\n\n" + D0)
    if squash:
        repo.g("merge", "--squash", "topic")
        repo.commit("squash\n\n" + D0)
    else:
        repo.g("merge", "--no-ff", "-m", "merge\n\n" + D0, "topic")
    code, out = repo.cli("attest", "a", "--at", checked, *REVIEW)
    assert code == 2 and "no matching snapshot" in out, out
    record(repo, "a", repo.g("rev-parse", f"{checked}:a"))
    assert set(levels(repo, "a").values()) == {("H1", "A0", "F-")}
    code, out = repo.cli("lint")
    assert code == 0 and "no snapshot in the file's first-parent sequence" in out, out
    code, out = repo.cli("gc", "--dry-run")
    assert code == 0 and "would delete reviews/content.toml" in out, out
    repo.write("a", topic)
    repo.commit("side bytes now land in the same file\n\n" + D0)
    assert set(levels(repo, "a").values()) == {("H1", "A1", "F2")}


def test_a_copy_under_the_old_name_cannot_extend_the_content_review(repo):
    repo.write("a", ["one"])
    repo.commit("add a\n\n" + D0)
    attest(repo, "a")
    repo.g("mv", "a", "b")
    repo.commit("rename a to b\n\n" + D0)
    repo.write("a", ["one"])
    repo.write("b", ["one", "unread append"])
    repo.commit("reuse a and append to b\n\n" + D0)
    assert levels(repo, "a") == {1: ("H1", "A0", "F-")}
    assert levels(repo, "b") == {1: ("H1", "A1", "F2"), 2: ("H1", "A0", "F-")}


def test_at_selects_old_bytes_under_the_recording_name(repo):
    repo.write("a", ["original"])
    original = repo.commit("add a\n\n" + D0)
    repo.g("mv", "a", "b")
    repo.commit("rename a to b\n\n" + D0)
    repo.write("a", ["other file"])
    repo.write("b", ["original", "new line"])
    repo.commit("reuse a and append to b\n\n" + D0)
    attest(repo, "b", "--at", original)
    assert 'path = "b"' in (repo.d / "reviews/content.toml").read_text()
    assert levels(repo, "b") == {1: ("H1", "A1", "F2"), 2: ("H1", "A0", "F-")}
    code, out = repo.cli("attest", "a", "--at", original, *REVIEW)
    assert code == 2 and "cannot establish the historical path" in out, out


@pytest.mark.parametrize("change", ["delete", "symlink", "mode"])
def test_content_lifetime(repo, change):
    path = repo.d / "a"
    path.write_text("file")
    original = repo.commit("add a\n\n" + D0)
    attest(repo, "a")
    if change == "delete":
        repo.g("rm", "a")
        repo.commit("delete a\n\n" + D0)
        path.write_text("file")
    elif change == "symlink":
        path.unlink()
        path.symlink_to("file")
    else:
        path.chmod(0o755)
    repo.commit(f"{change} a\n\n" + D0)
    assert repo.g("rev-parse", f"{original}:a") == repo.g("rev-parse", "HEAD:a")
    expected = ("H1", "A1", "F2") if change == "mode" else ("H1", "A0", "F-")
    assert levels(repo, "a") == {1: expected}
    code, out = repo.cli("gc", "--dry-run")
    assert code == 0 and ("would delete reviews/content.toml" in out) == (change != "mode"), out


def test_self_freshness_compares_bytes_after_a_type_change(repo, tmp_path):
    repo.g("switch", "-qc", "topic")
    path = repo.d / "a.py"
    path.write_text("target")
    repo.commit("write a")
    code, out = repo.cli("attest", "--self", "a.py", *REVIEW)
    assert code == 0, out
    repo.commit("self review")
    path.unlink()
    path.symlink_to("target")
    repo.commit("same blob, different type")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0, out
    repo.g("switch", "-q", "main")
    repo.g("merge", "--no-ff", "-m", "merge\n\n" + D0, "topic")
    assert levels(repo, "a.py") == {1: ("H1", "A1", "F2")}


def test_ambiguous_human_binding_gives_neither_file_credit_and_blocks_gc(repo):
    repo.write("a", ["original"])
    repo.commit("add a\n\n" + D0)
    code, out = repo.cli("attest", "a", "-H", "H3", "--reviewed-by", "Jane")
    assert code == 0, out
    repo.commit("human reviews a\n\n" + D0)
    repo.g("mv", "a", "b")
    repo.commit("rename a to b\n\n" + D0)
    repo.write("a", ["original"])
    repo.commit("reuse a with the same bytes\n\n" + D0)
    assert levels(repo, "a") == levels(repo, "b") == {1: ("H1", "A0", "F-")}
    code, out = repo.cli("lint")
    assert code == 1 and "SIGNOFF.toml [[attestations]] entry 1: ambiguous human attestation of a" in out, out
    assert "re-attest under the current name or use a commit target" in out, out
    code, out = repo.cli("gc", "--dry-run")
    assert code == 2 and "ambiguous human attestation" in out and "would delete" not in out, out
    code, out = repo.cli("attest", "b", "-H", "H3", "--reviewed-by", "Jane")
    assert code == 0, out
    assert levels(repo, "b") == {1: ("H3", "A0", "F-")}


@pytest.mark.parametrize("clear", [False, True])
def test_compare_reports_marks_findings_and_an_inactive_review(repo, tmp_path, clear):
    repo.write("a", ["original"])
    repo.commit("add a\n\n" + D0)
    attest(repo, "a")
    before = tmp_path / "before.json"
    code, report = repo.cli("report", "--json")
    assert code == 0, report
    legacy = json.loads(report)
    del legacy["review_entries"]
    before.write_text(json.dumps(legacy))
    repo.write("a", ["different"])
    repo.commit("replace reviewed line\n\n" + D0)
    if clear:
        code, out = repo.cli("attest", "a", "-a", "A1", "--findings", "none", "--ai-reviewed-by", "Reviewer",
                             "--to", "reviews/cleared.toml")
        assert code == 0, out
        repo.commit("review the replacement\n\n" + D0)
    after = tmp_path / "after.json"
    code, report = repo.cli("report", "--json")
    assert code == 0, report
    after.write_text(report)
    script = Path(__file__).resolve().parents[1] / "scripts" / "compare_reports.py"
    out = subprocess.check_output([sys.executable, str(script), str(before), str(after)], text=True)
    if clear:
        assert "a F 1: F2 -> F0 (newly cleared F2)" in out
    else:
        assert "a A 1: A1 -> A0" in out and "a F 1: F2 -> F- (lost F2)" in out
    assert "reviews/content.toml entry 1 (a): no longer covers any line" in out


def test_at_accepts_side_bytes_that_match_a_new_file_after_landing(repo):
    repo.g("switch", "-qc", "topic")
    repo.write("a", ["new file"])
    checked = repo.commit("add a")
    repo.g("switch", "-q", "main")
    repo.g("merge", "--no-ff", "-m", "merge\n\n" + D0, "topic")
    attest(repo, "a", "--at", checked)
    assert levels(repo, "a") == {1: ("H1", "A1", "F2")}


def test_unbound_ai_review_does_not_retarget_when_its_name_reappears(repo):
    repo.write("a", ["reviewed"])
    before = repo.commit("add a\n\n" + D0)
    repo.g("mv", "a", "b")
    repo.commit("rename a to b\n\n" + D0)
    record(repo, "a", repo.g("rev-parse", f"{before}:a"))
    repo.write("a", ["reviewed"])
    repo.commit("put another file at a\n\n" + D0)
    assert levels(repo, "a") == levels(repo, "b") == {1: ("H1", "A0", "F-")}
    code, out = repo.cli("lint")
    assert code == 0 and "no bound snapshot" in out, out


def test_needed_historical_blob_unavailable_stops_report(repo):
    repo.write("a", ["before", "must still be checked"])
    repo.commit("add a\n\n" + D0)
    checked = repo.g("rev-parse", "HEAD:a")
    attest(repo, "a")
    repo.write("a", ["after", "must still be checked"])
    repo.commit("edit a\n\n" + D0)
    # The snapshot is indispensable to finding which of its line origins survived.
    (repo.d / ".git" / "objects" / checked[:2] / checked[2:]).unlink()
    code, out = repo.cli("report", "--json")
    assert code == 2 and "git" in out and "Traceback" not in out, out
