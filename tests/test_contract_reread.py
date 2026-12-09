"""The findings of the re-read of the revised 1.0 contract (GPT Sol)."""
import json

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("a.py", ["a"])
    r.sha = r.commit("init\n\n" + D0)
    return r


def desc(tmp_path, text=D0):
    d = tmp_path / "d.md"
    d.write_text(text)
    return str(d)


def test_a_record_without_a_reviewer_is_refused_whatever_it_covers(repo):
    repo.write("reviews/r.toml", [f'[[attestations]]\ncommit = "{repo.sha}"\nAI-Review = "A1"\nAI-Review-Findings = "none"'])
    repo.commit("a broken record\n\n" + D0)
    code, out = repo.cli("lint")
    assert code == 2 and "AI-Reviewed-by is required" in out


def test_the_tree_json_has_the_pull_request(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["x"])
    repo.commit("b")
    code, out = repo.cli("report", "--tree", "--json", "--declare-from", desc(tmp_path, D0.replace("A0", "A2")),
                         "--base", "main")
    # 0.37.0: a description that gives an AI review is an error that says where AI reviews go
    assert code == 0 and any("its line 'AI-Review: A2'" in e for e in json.loads(out)["pull_request"]["errors"])


def test_diff_json_lists_the_repositorys_problems(repo):
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write('\n[[commits]]\ncommit = "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n')
    repo.commit("a correction of no commit\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["x"])
    repo.commit("b")
    code, out = repo.cli("diff", "main", "--json")
    assert any("deadbeef" in p for p in json.loads(out)["problems"]), out


def test_findings_lines_of_a_landed_message_arent_read(repo):
    # 0.37.0: a message gives no AI review, so its findings lines, valid or not, aren't read (before, an invalid one
    # next to a valid one was an error)
    repo.write("f.py", ["x"])
    repo.commit("f\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A1\n"
                "AI-Reviewed-by: Claude Opus 6 (Anthropic), new session\nAI-Review-Findings: none\nAI-Review-Findings: wat\n")
    assert repo.cli("lint")[0] == 0
