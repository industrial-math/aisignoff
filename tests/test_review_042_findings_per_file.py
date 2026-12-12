"""Findings per file in one 'attest' call (0.42.0): '--finding SEVERITY=PATH', repeatable, gives one file of an AI
review its own findings, and '--findings' those of every file no '--finding' names. The finest unit of a review stays a
commit together with one file: '--self' and whole-file reviews write one entry per file already, and '--commit' with
'--finding' writes one entry per changed file, each with 'commit' and 'path'."""
import json

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401
from test_review_041_self_blobs import DECL, branch, check, edit, levels

REVIEWER = "GPT Sol (OpenAI), reviews/pr.md"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", [f"line {n}" for n in range(1, 21)])
    r.write("b.py", ["b"])
    r.write("c.py", ["c"])
    r.commit("base\n\n" + DECL)
    (tmp_path / "desc.md").write_text(DECL)
    r.desc = str(tmp_path / "desc.md")
    return r


def attest(r, *args, findings="none", name="pr", mode=("--self",)):
    r.write(f"reviews/{name}.md", ["report"])
    return r.cli("attest", *mode, "-a", "A2", "--findings", findings, "--ai-reviewed-by",
                 f"GPT Sol (OpenAI), reviews/{name}.md", "--to", f"reviews/{name}.toml", *args)


def two_files(r):
    r.g("checkout", "-q", "-b", "pr")
    edit(r, "a.py", 2, "changed")
    edit(r, "b.py", 1, "changed")
    r.commit("change")


def entries(r, name="pr"):
    from aisignoff.config import parse_record_file
    return parse_record_file((r.d / f"reviews/{name}.toml").read_text(), f"reviews/{name}.toml")


def test_self_two_findings_and_a_default(repo):
    two_files(repo)
    repo.write("c.py", ["new c"])
    repo.commit("c too")
    code, out = attest(repo, "--finding", "major=a.py", "--finding", "trivial=b.py")
    assert code == 0, out
    assert "Findings other than none: a.py (major), b.py (trivial)." in out, out
    got = {e.path: e.values["AI-Review-Findings"] for e in entries(repo)}
    assert got == {"a.py": "major", "b.py": "trivial", "c.py": "none"}, got
    repo.write("reviews/pr.md", ["report"])
    repo.commit("review")
    lv = {p: {f for a, f in levels(repo, p).values() if a == "A2"} for p in got}
    assert lv == {"a.py": {"F2"}, "b.py": {"F0"}, "c.py": {"F0"}}, lv
    code, out = repo.cli("report", "--json")
    assert code == 0, out
    files = {f["path"]: f for f in json.loads(out)["files"]}
    shown = {p: [x["Findings"] for x in files[p]["parts"] if x["AI-Review"] == "A2"] for p in ("a.py", "b.py", "c.py")}
    assert shown == {"a.py": ["F2"], "b.py": ["F0"], "c.py": ["F0"]}, shown


def test_self_findings_are_the_most_severe_for_the_pull_request(repo):
    two_files(repo)
    code, out = attest(repo, "--finding", "major=a.py", "--finding", "trivial=b.py")
    assert code == 0, out
    repo.commit("review")
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    pr = json.loads(out)["pull_request"]
    assert pr["AI-Review-Findings"] == "major", pr


def test_commit_with_findings_writes_one_entry_per_changed_file(repo):
    for name, line in (("a.py", "A"), ("b.py", "B")):
        edit(repo, name, 1, line)
    repo.commit("landed\n\n" + DECL)
    sha = repo.g("rev-parse", "HEAD")
    code, out = attest(repo, "--finding", "major=a.py", mode=("--commit", sha))
    assert code == 0 and "2 file(s)" in out and "a.py (major)" in out, out
    es = entries(repo)
    assert {(e.commit, e.path, e.values["AI-Review-Findings"]) for e in es} == {(sha, "a.py", "major"),
                                                                             (sha, "b.py", "none")}, es
    assert not [e for e in es if e.path is None]
    repo.commit("review")
    lv = {p: {f for a, f in levels(repo, p).values() if a == "A2"} for p in ("a.py", "b.py")}
    assert lv["a.py"] == {"F2"} and lv["b.py"] == {"F0"}, lv
    assert levels(repo, "c.py")[1] == ("A0", "F-")


def test_commit_without_finding_is_as_before(repo):
    edit(repo, "a.py", 1, "A")
    repo.commit("landed\n\n" + DECL)
    code, out = attest(repo, mode=("--commit", "HEAD"))
    assert code == 0, out
    assert [e.path for e in entries(repo)] == [None]


def test_commit_finding_of_a_file_it_didnt_change_is_an_error(repo):
    edit(repo, "a.py", 1, "A")
    repo.commit("landed\n\n" + DECL)
    code, out = attest(repo, "--finding", "major=c.py", mode=("--commit", "HEAD"))
    assert code == 2 and "names c.py" in out, out


def test_commit_with_paths_and_findings(repo):
    for name in ("a.py", "b.py"):
        edit(repo, name, 1, "X")
    repo.commit("landed\n\n" + DECL)
    code, out = attest(repo, "a.py", "--finding", "minor=a.py", mode=("--commit", "HEAD"))
    assert code == 0, out
    assert [(e.path, e.values["AI-Review-Findings"]) for e in entries(repo)] == [("a.py", "minor")]
    code, out = attest(repo, "a.py", "--finding", "minor=b.py", name="x", mode=("--commit", "HEAD"))
    assert code == 2 and "names b.py" in out, out


def test_whole_files_with_findings(repo):
    code, out = attest(repo, "a.py", "b.py", "--finding", "critical=b.py", mode=())
    assert code == 0, out
    got = {e.path: e.values["AI-Review-Findings"] for e in entries(repo)}
    assert got == {"a.py": "none", "b.py": "critical"}, got
    assert "b.py (critical)" in out
    code, out = attest(repo, "a.py", "--finding", "major=c.py", name="y", mode=())
    assert code == 2 and "names c.py" in out, out


def test_self_finding_of_an_unrecorded_path_is_an_error(repo):
    two_files(repo)
    for args in (["--finding", "major=c.py"], ["a.py", "--finding", "major=b.py"]):
        code, out = attest(repo, *args)
        assert code == 2 and "names " in out and ".py" in out, out
        assert not (repo.d / "reviews/pr.toml").exists()


@pytest.mark.parametrize("args, message", [
    (["--finding", "major=a.py", "--finding", "minor=a.py"], "a.py twice"),
    (["--finding", "serious=a.py"], "not a severity"),
    (["--finding", "major"], "SEVERITY=PATH"),
    (["--finding", "major="], "SEVERITY=PATH"),
])
def test_usage_errors(repo, args, message):
    two_files(repo)
    code, out = attest(repo, *args)
    assert code == 2 and message in out, out


def test_finding_needs_an_ai_review(repo):
    two_files(repo)
    code, out = repo.cli("attest", "a.py", "-H", "H1", "--reviewed-by", "Dev", "--finding", "major=a.py")
    assert code == 2 and "--finding" in out and "-a A1" in out, out
    code, out = repo.cli("attest", "a.py", "--finding", "major=a.py")
    assert code == 2, out


def land(r, branch_name):
    """Squash the branch into main as one commit with a declaration (the way a pull request lands)."""
    r.g("checkout", "-q", "main")
    r.g("merge", "--squash", branch_name)
    r.commit("Land (#1)\n\n" + DECL)
    return r.g("rev-parse", "HEAD")


def test_a_later_review_of_none_clears_only_that_file(repo):
    two_files(repo)
    code, out = attest(repo, "--finding", "major=a.py", "--finding", "minor=b.py")
    assert code == 0, out
    repo.commit("review")
    sha = land(repo, "pr")
    lv = {p: {f for a, f in levels(repo, p).values() if a == "A2"} for p in ("a.py", "b.py")}
    assert lv == {"a.py": {"F2"}, "b.py": {"F1"}}, lv
    # a later review of the landed commit, same level, finds nothing in a.py: only a.py is cleared
    repo.g("checkout", "-q", "-b", "again")
    code, out = attest(repo, "a.py", name="second", mode=("--commit", sha))
    assert code == 0, out
    repo.commit("second review")
    land(repo, "again")
    lv = {p: {f for a, f in levels(repo, p).values() if a == "A2"} for p in ("a.py", "b.py")}
    assert lv == {"a.py": {"F0"}, "b.py": {"F1"}}, lv


def test_the_findings_of_the_pull_request_are_the_most_severe_of_all_its_entries(repo):
    """Not the findings of the highest review or of the last entry: an A1 that finds major and an A2 that finds none.
    The level is the lowest over the files (0.46.0: test_review_046_whole_change), so A1."""
    two_files(repo)
    repo.write("reviews/pr.md", ["report"])
    code, out = repo.cli("attest", "--self", "-a", "A1", "--findings", "major", "--ai-reviewed-by", "GPT Terra (OpenAI)",
                         "--to", "reviews/first.toml", "a.py")
    assert code == 0, out
    code, out = attest(repo, "b.py", name="pr")
    assert code == 0, out
    repo.commit("reviews")
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    pr = json.loads(out)["pull_request"]
    assert pr["AI-Review"] == "A1" and pr["AI-Review-Findings"] == "major", pr
