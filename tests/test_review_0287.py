"""The findings of the review of 0.28.7 against the draft 1.0 contract (reviews/2026-12-03-v0.28.7-contract-sol.md): a
moved review folder with two equal records, a review of a merged branch's content that lacked a line, a merge of the
change's own at the tip of its branch, "Models ...:" as a reviewer, the cache under the C locale, repository problems
in report --json, a cutoff outside the default branch for badge --commits."""
import json
import os
import subprocess
import sys

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

CONFIG = 'version = 4\n[history]\ndefault-branch = "main"\n'
G0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Sam\nAI-Review: A0"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d, CONFIG)
    r.write("code.txt", ["original line", "second original line"])
    r.first = r.commit("Initial content\n\n" + G0)
    return r


def parts(repo):
    code, out = repo.cli("report", "--json")
    assert code == 0, out
    f = next(x for x in json.loads(out)["files"] if x["path"] == "code.txt")
    return {n: p["Findings"] for p in f["parts"] for a, b in p["runs"] for n in range(a, b + 1)}


# ---------------------------------------------------------------- 1. two equal records moved with the folder
def test_moving_the_folder_keeps_the_place_of_each_of_two_equal_records(repo):
    for name, findings in (("older-a", "none"), ("older-b", "none"), ("newest", "critical")):
        code, out = repo.cli("attest", "code.txt", "-a", "A1", "--findings", findings, "--ai-reviewed-by", "Reviewer",
                             "--to", f"reviews/{name}.toml")
        assert code == 0, out
        repo.commit(f"Add {name} review")
    assert parts(repo)[1] == "F3"
    repo.g("mv", "reviews", "reports")
    (repo.d / "SIGNOFF.toml").write_text(CONFIG + '[review]\ndir = "reports"\n')
    repo.commit("Move the review folder\n\n" + G0)
    assert parts(repo)[1] == "F3"


# ---------------------------------------------------------------- 2. side-only content after a merge
def test_a_side_only_review_does_not_clear_findings_after_merge(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    repo = Repo(tmp_path / "r", CONFIG)
    repo.write("code.txt", ["original line", "second original line"])
    repo.write("reviews/initial.toml", ['[[attestations]]\ncommit = "self"\nAI-Review = "A1"\n'
                                        'AI-Reviewed-by = "First reviewer"\nAI-Review-Findings = "critical"'])
    repo.commit("Initial\n\n" + G0)
    repo.g("switch", "-qc", "topic")
    repo.write("code.txt", ["original line", "side draft line"])
    checked = repo.commit("Side version\n\n" + G0)
    repo.g("switch", "-q", "main")
    repo.g("merge", "--no-ff", "--no-commit", "topic")
    repo.write("code.txt", ["original line", "second original line", "side draft line"])
    repo.commit("Merge with additional lines\n\n" + G0)
    code, out = repo.cli("attest", "code.txt", "--at", checked, "-a", "A1", "--findings", "none",
                         "--ai-reviewed-by", "Second reviewer", "--to", "reviews/side.toml")
    assert code == 2 and "no matching snapshot" in out, out
    blob = repo.g("rev-parse", f"{checked}:code.txt")
    repo.write("reviews/side.toml", [f'[[attestations]]\npath = "code.txt"\nblob = "{blob}"\nAI-Review = "A1"\n'
                                    'AI-Reviewed-by = "Second reviewer"\nAI-Review-Findings = "none"'])
    repo.commit("Legacy review of the side version")
    assert parts(repo) == {1: "F3", 2: "F3", 3: "F-"}


# ---------------------------------------------------------------- 3. a merge at the tip of the change's branch
def test_a_merge_of_the_changes_own_at_its_tip_is_checked(repo, tmp_path):
    repo.g("switch", "-qc", "nested")
    repo.write("code.txt", ["nested change", "second original line"])
    repo.commit("Nested change\n\n" + G0)
    repo.g("switch", "-qc", "topic", repo.first)
    repo.g("merge", "--no-ff", "--no-commit", "nested")
    repo.write("code.txt", ["nested change", "agent wrote this at the merge"])
    repo.commit("Real topic branch merge\n\n" + G0.replace("G0", "G3\nAssisted-by: Model"))
    desc = tmp_path / "d.md"
    desc.write_text(G0)
    code, out = repo.cli("lint", "--base", "main", "--declare-from", str(desc))
    assert code == 1 and "says G3, above the G0" in out


# ---------------------------------------------------------------- 4. "Models ...:" names no reviewer
def test_an_a_box_with_models_in_a_landed_message_is_ignored(tmp_path, monkeypatch):
    # 0.37.0: an A box declares nothing, so "Models ...:" is neither a reviewer nor an error
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    repo = Repo(tmp_path / "r", CONFIG)
    repo.write("code.txt", ["x"])
    repo.commit("Boxes\n\n- [x] **G0** Written by a human\n- [x] **H1** I ran the tests\n"
                "- [x] **A2** Models supported: example\n\nAI-Review-Findings: none\n")
    assert repo.cli("lint")[0] == 0


# ---------------------------------------------------------------- 5. the cache under the C locale
def test_the_cache_works_in_a_folder_that_isnt_ascii_under_the_c_locale(tmp_path, monkeypatch):
    monkeypatch.delenv("AISIGNOFF_NO_CACHE", raising=False)
    (tmp_path / "café").mkdir()
    repo = Repo(tmp_path / "café", CONFIG)
    repo.write("code.txt", ["x"])
    repo.commit("code\n\n" + G0)
    env = dict(os.environ, LC_ALL="C", LANG="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0",
               XDG_CACHE_HOME=str(tmp_path / "cache"))
    r = subprocess.run([sys.executable, "-m", "aisignoff", "report", "--json"], cwd=repo.d, env=env,
                       capture_output=True)
    assert r.returncode == 0, r.stderr


# ---------------------------------------------------------------- 6. repository problems in report --json
def test_report_json_lists_the_problems_lint_fails_on(repo):
    repo.write("reviews/bad.toml", ['[[attestations]]\ncommit = "1234567890123456789012345678901234567890"\nAI-Review = "A1"\n'
                                    'AI-Reviewed-by = ["Reviewer"]\nAI-Review-Findings = "none"'])
    repo.commit("a record of no commit")
    assert repo.cli("lint")[0] == 1
    for args in ((), ("--tree",)):
        code, out = repo.cli("report", "--json", *args)
        assert code == 0 and any("1234567" in p for p in json.loads(out)["problems"])


# ---------------------------------------------------------------- 7. the cutoff of badge --commits
def test_badge_commits_refuses_a_cutoff_outside_the_default_branch(repo, tmp_path):
    repo.g("switch", "-qc", "topic")
    repo.write("other.txt", ["x"])
    topic = repo.commit("topic\n\n" + G0)
    repo.g("switch", "-q", "main")
    (repo.d / "SIGNOFF.toml").write_text(CONFIG.replace("[history]\n", f'[history]\nrequire-trailers-since = "{topic}"\n'))
    repo.commit("cutoff\n\n" + G0)
    assert repo.cli("lint")[0] == 2
    assert repo.cli("badge", "--commits", "--out", str(tmp_path / "b"))[0] == 2
