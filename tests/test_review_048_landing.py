"""One landing population for the preview and the historical commit badge."""
import json

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401
from test_review_032 import A1, D0, TOML, part
from test_review_048_moves import check, settings


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    r = Repo(root, TOML)
    r.write("a", ["A"])
    r.write("b", ["B", "last"])
    r.g("add", "-A")
    r.g("commit", "-q", "--amend", "--no-edit")
    return r


def attest(r, name="a"):
    code, out = r.cli("attest", "--self", name, "-a", "A1", "--findings", "major", "--ai-reviewed-by", "Reviewer",
                      "--to", "reviews/r.toml")
    assert code == 0, out
    r.commit("record")


def land(r, squash):
    r.g("switch", "-q", "main")
    if squash:
        r.g("merge", "-q", "--squash", "pr")
        return r.commit("Change (#1)\n\n" + D0)
    r.g("merge", "-q", "--no-ff", "-m", "Change (#1)\n\n" + D0, "pr")
    return r.g("rev-parse", "HEAD")


def badge(r, tmp_path):
    folder = tmp_path / "badges"
    code, out = r.cli("badge", "--commits", "--out", str(folder))
    assert code == 0, out
    return json.loads((folder / "ai-review.json").read_text())["message"]


@pytest.mark.parametrize("squash", [False, True])
@pytest.mark.parametrize("kind", ["rename", "add-empty", "empty", "delete", "delete-line", "whitespace", "mode",
                                 "override", "override-mode"])
def test_the_same_files_land_in_the_pr_and_commit(repo, tmp_path, kind, squash):
    if kind in {"override", "override-mode"}:
        with (repo.d / "SIGNOFF.toml").open("a") as f:
            f.write('\n[[annotations]]\npath = "b"\nprecedence = "override"\nAI-Generation = "G0"\n'
                    'Human-Review = "H0"\nReviewed-by = "Jane"\n')
        repo.commit("base override")  # intentionally has no generation declaration
    repo.g("switch", "-qc", "pr")
    repo.write("a", ["changed"])
    if kind == "rename":
        repo.g("mv", "b", "c")
    elif kind == "add-empty":
        repo.write("c", [])
    elif kind == "empty":
        repo.write("b", [])
    elif kind == "delete":
        repo.g("rm", "-q", "b")
    elif kind == "delete-line":
        repo.write("b", ["B"])
    elif kind == "whitespace":
        repo.write("b", ["B", "  last"])
    elif kind in {"mode", "override-mode"}:
        (repo.d / "b").chmod(0o755)
    elif kind == "override":
        repo.write("b", ["overridden new line"])
    repo.commit("edit")
    attest(repo)
    code, out = check(repo, tmp_path, command=("report", "--json"))
    assert code == 0, out
    pr = json.loads(out)["pull_request"]
    a0 = kind in {"add-empty", "empty", "override"}
    level = "A0" if a0 else "A1"
    assert pr["AI-Review"] == level and pr["AI-Review-Findings"] == "major", pr
    assert pr["AI-Reviewed-by"] == ([] if a0 else ["Reviewer"]), pr
    code, out = check(repo, tmp_path)
    assert code == 0 and f"Pull request AI review: {level} (findings: major)" in out, out
    land(repo, squash)
    assert badge(repo, tmp_path) == ("A0 100%" if a0 else "A0 50% · A1 50%")


@pytest.mark.parametrize("adds_line", [False, True])
def test_text_after_binary_follows_git_line_attribution(repo, tmp_path, adds_line):
    (repo.d / "b").write_bytes(b"first\nold\0binary\n")
    repo.commit("binary base")
    repo.g("switch", "-qc", "pr")
    repo.write("a", ["changed"])
    repo.write("b", ["first", "new text"] if adds_line else ["first"])
    repo.commit("switch to text")
    attest(repo)
    code, out = check(repo, tmp_path, command=("report", "--json"))
    assert code == 0, out
    assert json.loads(out)["pull_request"]["AI-Review"] == ("A0" if adds_line else "A1")
    land(repo, squash=False)
    assert badge(repo, tmp_path) == ("A0 100%" if adds_line else "A0 50% · A1 50%")


def test_the_badge_counts_an_added_record_with_a_duplicate_deleted_blob(repo, tmp_path):
    record = '[[attestations]]\ncommit = "self"\npath = "a"\n' + A1.format(f="major")
    repo.write("draft/r.toml", [record])
    repo.g("add", "-A")
    repo.g("commit", "-q", "--amend", "--no-edit")
    (repo.d / "reviews").mkdir()
    repo.g("mv", "draft/r.toml", "reviews/r.toml")
    repo.write("a", ["new line"])
    repo.commit("record and edit directly\n\n" + D0)
    assert part(repo, "a", "AI-Review", "Findings") == [[[[1, 1]], "A1", "F2"]]
    assert badge(repo, tmp_path) == "A0 50% · A1 50%"


def test_historical_records_survive_an_exact_move_a_repair_and_gc(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("a", ["change"])
    repo.commit("edit")
    attest(repo)
    landed = land(repo, squash=False)
    assert badge(repo, tmp_path) == "A0 50% · A1 50%"
    repo.g("mv", "reviews", "checks")
    settings(repo, "checks")
    repo.commit("move")
    assert badge(repo, tmp_path) == "A0 50% · A1 50%"
    assert part(repo, "a", "AI-Review", "Findings") == [[[[1, 1]], "A1", "F2"]]
    record = repo.d / "checks/r.toml"
    record.write_text(record.read_text().replace('"A1"', '"A2"').replace('"major"', '"none"'))
    repo.commit("direct repair")
    assert part(repo, "a", "AI-Review", "Findings") == [[[[1, 1]], "A2", "F0"]]
    assert badge(repo, tmp_path) == "A0 50% · A1 50%"
    repo.write("a", ["replaced completely"])
    repo.commit("replace reviewed line")
    code, out = repo.cli("gc")
    assert code == 0 and not record.exists(), out
    repo.commit("remove dead record")
    assert badge(repo, tmp_path) == "A0 50% · A1 50%"
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{landed}"\n[review]\ndir = "checks"\n')
    assert badge(repo, tmp_path) == "A0 100%"


def test_badge_uses_current_ignore_revs_but_units_keep_their_owner(repo, tmp_path):
    repo.write("a", ["some words to match to the previous text"])
    repo.commit("seed matching text")
    repo.g("switch", "-qc", "pr")
    repo.write("a", ["some WORDS to match to the previous text"])
    repo.write("unit", [])
    repo.commit("reformat and create an empty file")
    attest(repo, "unit")
    landed = land(repo, squash=True)
    assert badge(repo, tmp_path) == "A0 100%"
    repo.write(".git-blame-ignore-revs", [landed])
    repo.commit("ignore the formatting commit")
    assert badge(repo, tmp_path) == "A0 50% · A1 50%"
    assert part(repo, "unit", "AI-Review", "Findings") == [[[[1, 1]], "A1", "F2"]]


def test_badge_uses_current_exclusions_and_overrides(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("a", ["changed"])
    repo.write("b", ["not reviewed"])
    repo.commit("edit")
    attest(repo)
    land(repo, squash=True)
    assert badge(repo, tmp_path) == "A0 100%"
    config = repo.d / "SIGNOFF.toml"
    config.write_text(TOML.replace("version = 4\n", 'version = 4\nexclude = ["b"]\n'))
    assert badge(repo, tmp_path) == "A0 50% · A1 50%"
    with config.open("a") as f:
        f.write('\n[[annotations]]\npath = "a"\nprecedence = "override"\nAI-Generation = "G0"\n'
                'Human-Review = "H0"\nReviewed-by = "Jane"\n')
    assert badge(repo, tmp_path) == "A0 100%"
