"""The migration to 0.37 (0.38.0, the decision on finding 4 of the contract in the review of 0.37.0): the script writes
the entry of a commit whose lines a record recorded after it reviews again without findings, so that a finding the
later review cleared stays cleared, and refuses to write entries for commits that a record entry names already
(unless --force). lint's note about the AI reviews of landed messages counts only the commits no record entry names,
and goes away once none is left; it never fails, also not under --strict."""
import subprocess
import sys
from pathlib import Path

import pytest

from aisignoff.project import Project
from test_review_018 import Repo, no_ci  # noqa: F401

SCRIPT = Path(__file__).parents[1] / "examples" / "migrate-ai-reviews.py"
DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", ["one"])
    r.write("reviews/pr1.md", ["report"])
    r.first = r.commit("Add a (#1)\n\n" + DECL + "AI-Review: A2\nAI-Reviewed-by: GPT Sol (OpenAI), reviews/pr1.md\n"
                       "AI-Review-Findings: major\n")
    r.write("b.py", ["b"])
    r.second = r.commit("Add b (#2)\n\n" + DECL + "AI-Review: A1\nAI-Reviewed-by: GPT Sol (OpenAI), new session\n"
                        "AI-Review-Findings: none\n")
    return r


def migrate(r, *args):
    p = subprocess.run([sys.executable, str(SCRIPT), "--root", str(r.d), "--branch", "main", *args],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def levels(r, name):
    res = {x.path: x for x in Project(r.d).results(quiet=True)}[name]
    return [(p.declaration.short(), p.declaration.findings) for p in res.parts for a, b in p.runs
            for _ in range(a, b + 1)]


def test_the_note_counts_the_commits_no_record_names(repo):
    code, out = repo.cli("lint", "--strict")
    assert code == 0 and "2 landed commit(s) name an AI review" in out and "those lines are A0" not in out, out
    # a later review of the first commit, by its hash
    repo.write("reviews/again.toml", ["[[attestations]]", f'commit = "{repo.first}"', 'AI-Review = "A2"',
                                      'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/pr1.md"',
                                      'AI-Review-Findings = "none"'])
    repo.commit("Review #1 again (#3)")
    code, out = repo.cli("lint", "--strict")
    assert code == 0 and "1 landed commit(s) name an AI review" in out, out
    code, out = migrate(repo, "--to", str(repo.d / "reviews/migrated.toml"))
    assert code == 0, out
    repo.commit("Migrate (#4)")
    code, out = repo.cli("lint", "--strict")
    assert code == 0 and "name an AI review" not in out, out


def test_a_commit_reviewed_again_later_is_migrated_without_findings(repo):
    repo.write("reviews/again.toml", ["[[attestations]]", f'commit = "{repo.first}"', 'AI-Review = "A2"',
                                      'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/pr1.md"',
                                      'AI-Review-Findings = "none"'])
    repo.commit("Review #1 again (#3)")
    assert levels(repo, "a.py") == [("G3 H1 A2", "none")]
    # a later review of the commit is no reason to refuse: its entry is written without findings
    code, out = migrate(repo, "--dry-run")
    assert code == 0 and "nothing is written" not in out and "would record" in out, out
    assert not list((repo.d / "reviews").glob("*migrated*"))
    code, out = migrate(repo, "--to", str(repo.d / "reviews/migrated.toml"))
    assert code == 0 and f"recorded {repo.first[:12]} A2 without findings: reviews/again.toml" in out, out
    text = (repo.d / "reviews/migrated.toml").read_text()
    assert text.count("AI-Review-Findings") == 1  # only the second commit's
    repo.commit("Migrate (#4)")
    # the finding the later review cleared stays cleared; the second commit's review is back
    assert levels(repo, "a.py") == [("G3 H1 A2", "none")]
    assert levels(repo, "b.py") == [("G3 H1 A1", "none")]
    # a second run finds every commit in the file the first one wrote, and refuses
    code, out = migrate(repo, "--to", str(repo.d / "reviews/again-migrated.toml"))
    assert code == 1 and "2 commit(s) are in a record file this script wrote already" in out, out
    assert f"{repo.first[:12]} has an entry already: reviews/migrated.toml entry 1" in out, out
    assert not (repo.d / "reviews/again-migrated.toml").exists()
    code, out = migrate(repo, "--force", "--to", str(repo.d / "reviews/again-migrated.toml"))
    assert code == 0 and "without findings" in out, out


def test_a_later_review_of_a_file_the_commit_changed(repo):
    blob = repo.g("rev-parse", "HEAD:a.py")
    repo.write("reviews/file.toml", ["[[attestations]]", 'path = "a.py"', f'blob = "{blob}"', 'AI-Review = "A2"',
                                     'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/pr1.md"',
                                     'AI-Review-Findings = "none"'])
    repo.commit("Review a.py (#3)")
    code, out = migrate(repo, "--to", str(repo.d / "reviews/migrated.toml"))
    assert code == 0 and f"recorded {repo.first[:12]} A2 without findings: reviews/file.toml" in out, out
    assert f"recorded {repo.second[:12]} A1 (none)" in out, out
