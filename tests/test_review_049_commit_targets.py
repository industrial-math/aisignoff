"""One commit target rule for blame origins, gate paths, the writer and GC."""

import json

import pytest

from aisignoff.landing import historical_landing_files
from aisignoff.config import load
from test_review_046_gate_path import gate, REVIEWER
from test_review_049_content_coverage import levels, REVIEW
from test_reviews_0331 import D0, desc, repo, TOML  # noqa: F401

ROWS = ["first", "second", "third"]


def duplicate(repo):
    repo.write("a", ROWS)
    source = repo.commit("add a\n\n" + D0)
    repo.g("rm", "a")
    repo.write("b", ROWS)
    repo.write("c", ROWS)
    copied = repo.commit("rename and duplicate a\n\n" + D0)
    assert repo.g("diff", "-M", "--name-status", source, copied) == "R100\ta\tb\nA\tc"
    return source, copied


def legacy(repo, name, sha, path=None):
    repo.write(f"reviews/{name}.toml", ["[[attestations]]", f'commit = "{sha}"',
                                       *([f'path = "{path}"'] if path else []), 'AI-Review = "A1"',
                                       f'AI-Reviewed-by = "{REVIEWER}"', 'AI-Review-Findings = "major"'])


@pytest.mark.parametrize("named", [False, True])
def test_duplicate_git_origins_share_commit_credit_and_gc(repo, named):
    source, copied = duplicate(repo)
    opts = ("a",) if named else ()
    code, out = repo.cli("attest", "--commit", source, *opts, *REVIEW, "--to", "reviews/commit.toml")
    assert code == 0, out
    repo.commit("review the commit\n\n" + D0)
    assert set(levels(repo, "b").values()) == set(levels(repo, "c").values()) == {("H1", "A1", "F2")}
    assert list(historical_landing_files(repo.d, load(repo.d), "reviews", copied, source,
                                         lambda: ["--root", "-w"])) == []
    repo.g("rm", "b")
    repo.commit("remove paired file\n\n" + D0)
    code, out = repo.cli("gc", "--dry-run")
    assert code == 0 and "Nothing to delete" in out, out
    assert set(levels(repo, "c").values()) == {("H1", "A1", "F2")}


def test_duplicate_content_only_covers_the_paired_file(repo):
    repo.write("a", ROWS)
    repo.commit("add a\n\n" + D0)
    code, out = repo.cli("attest", "a", *REVIEW, "--to", "reviews/content.toml")
    assert code == 0, out
    repo.commit("review content\n\n" + D0)
    repo.g("rm", "a")
    repo.write("b", ROWS)
    repo.write("c", ROWS)
    repo.commit("rename and duplicate a\n\n" + D0)
    assert set(levels(repo, "b").values()) == {("H1", "A1", "F2")}
    assert set(levels(repo, "c").values()) == {("H1", "A0", "F-")}
    repo.g("rm", "b")
    repo.commit("remove paired file\n\n" + D0)
    code, out = repo.cli("gc", "--dry-run")
    assert code == 0 and "would delete reviews/content.toml" in out, out


@pytest.mark.parametrize("named", [False, True])
def test_preflight_and_gate_use_both_duplicate_paths(repo, tmp_path, named):
    repo.write(".github/aisignoff-gate.toml", [gate("c")])
    repo.commit("gate with stricter rule for c\n\n" + D0)
    source, _ = duplicate(repo)
    repo.g("switch", "-qc", "review")
    opts = ("a",) if named else ()
    code, out = repo.cli("attest", "--commit", source, *opts, "-a", "A1", "--findings", "major",
                         "--ai-reviewed-by", REVIEWER)
    assert code == 2 and "needs tier 2 for an A1 review of c" in out, out
    legacy(repo, "commit", source, "a" if named else None)
    repo.commit("add a record by hand")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, ""), "--base", "main")
    assert code == 1 and "needs tier 2 for an A1 review of c" in out, out


@pytest.mark.parametrize("named", [False, True])
def test_nested_commit_targets_stay_inside_the_project(repo, named):
    repo.write("proj/SIGNOFF.toml", [TOML])
    repo.write("proj/a", ["stays inside"])
    repo.write("proj/leaves", ["comes back"])
    repo.write("outside", ["starts outside"])
    source = repo.commit("add inside and outside paths\n\n" + D0)
    repo.g("mv", "outside", "proj/inside")
    repo.g("mv", "proj/leaves", "away")
    repo.commit("cross the project boundary\n\n" + D0)
    repo.g("mv", "away", "proj/back")
    repo.commit("return to the project\n\n" + D0)
    root = ("--root", "proj")
    # CLI paths are resolved relative to the caller's directory, even with --root.
    opts = ("proj/a",) if named else ()
    code, out = repo.cli(*root, "attest", "--commit", source, *opts, *REVIEW)
    assert code == 0, out
    repo.commit("review within proj\n\n" + D0)
    assert levels(repo, "a", *root) == {1: ("H1", "A1", "F2")}
    assert levels(repo, "inside", *root) == levels(repo, "back", *root) == {1: ("H1", "A0", "F-")}
    if named:
        code, out = repo.cli(*root, "attest", "--commit", source, "outside", *REVIEW)
        assert code == 2 and "outside the project root" in out, out
    repo.g("rm", "proj/a")
    repo.commit("remove the only remaining target\n\n" + D0)
    code, out = repo.cli(*root, "gc", "--dry-run")
    assert code == 0 and "would delete reviews/" in out, out


def test_duplicate_with_no_landed_lines_has_an_a0_summary(repo, tmp_path):
    rules = 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\nmin-ai = "A1"'
    repo.write(".github/aisignoff-gate.toml", [rules])
    repo.write("a", ROWS)
    repo.commit("add gate and a\n\n" + D0)
    repo.g("switch", "-qc", "change")
    repo.g("rm", "a")
    repo.write("b", ROWS)
    repo.write("c", ROWS)
    repo.commit("rename and duplicate a")
    description = desc(tmp_path)
    code, out = repo.cli("lint", "--declare-from", description, "--base", "main")
    assert code == 0, out
    code, out = repo.cli("attest", "--self", "c", *REVIEW)
    assert code == 0, out
    repo.commit("review c")
    code, out = repo.cli("report", "--json", "--declare-from", description, "--base", "main")
    assert code == 0, out
    pr = json.loads(out)["pull_request"]
    assert (pr["AI-Review"], pr["AI-Reviewed-by"], pr["AI-Review-Findings"]) == ("A0", [], "major"), pr
