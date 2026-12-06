"""The findings of the independent core review of 0.31.1."""
import json

import pytest

from aisignoff.config import ConfigError, load
from aisignoff.history import parse_checkboxes, _level_value
from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("a.py", ["a"])
    r.commit("init\n\n" + D0)
    return r


def record(repo, sha, name="r.toml"):
    repo.write(f"reviews/{name}", [f'[[attestations]]\ncommit = "{sha}"\nAI-Review = "A1"\n'
                                   'AI-Reviewed-by = "Claude Opus 5 (Anthropic), new session"\nAI-Review-Findings = "none"'])
    repo.commit("review\n\n" + D0)


# ---------------------------------------------------------------- errors of a landed AI review a record clears
@pytest.mark.parametrize("ai", ["AI-Review: A1\nAI-Reviewed-by: M, new session\nAI-Review-Findings: high\n",
                                "AI-Review: A1\nAI-Review: A2\nAI-Reviewed-by: M, r.md\nAI-Review-Findings: none\n"])
def test_a_recorded_review_replaces_a_landed_ai_review_that_breaks_a_rule(repo, ai):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\n" + ai)
    assert repo.cli("lint")[0] == 1
    record(repo, sha)
    code, out = repo.cli("lint")
    assert code == 0, out


def test_two_ticked_generations_are_a_problem_of_the_generation_only(repo):
    body = ("PR\n\n- [ ] **G2** x\n- [x] **G3** y\n- [x] **G2** z\n- [x] **Claude Opus 5** (Anthropic)\n"
            "- [x] **H1** ran\n- [x] **A1** A new AI session, without the generating conversation, checked. Model: M, new session\n")
    pieces = parse_checkboxes(body, "Jane <j@x>", "c")
    assert pieces[0].problems and not pieces[1].problems and not pieces[2].problems
    repo.write("f.py", ["x"])
    sha = repo.commit(body + "\nAI-Review-Findings: none\n")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nAI-Generation = "G3"\nAssisted-by = "Claude Opus 5 (Anthropic)"\n')
    repo.commit("correct\n\n" + D0)
    code, out = repo.cli("lint")
    assert code == 0, out


# ---------------------------------------------------------------- old-template words: the box's own label only
def test_the_reviewers_words_dont_change_the_level_of_a_box():
    body = ("- [x] **G3** a\n- [x] **Claude Opus 5** (Anthropic)\n- [x] **H1** b\n"
            "- [x] **A2** A different, capable model did that check. Model and report: GPT Sol 6 (OpenAI) in a new AI "
            "session, without the generating conversation, reviews/r.md\n")
    assert parse_checkboxes(body, "J <j@x>", "c")[2].level == "A2"
    body = body.replace("in a new AI session, without the generating conversation", "which checked its own work")
    assert parse_checkboxes(body, "J <j@x>", "c")[2].level == "A2"
    old_a3 = "- [x] **A3** A new AI session, without the generating conversation, did more. Model: GPT Sol 6 (OpenAI)\n"
    assert parse_checkboxes(body.split("- [x] **A2**")[0] + old_a3, "J <j@x>", "c")[2].level == "A3"


def test_an_invalid_level_ranks_below_every_level():
    assert _level_value("a2") == -1 and _level_value("A4") == -1 and _level_value("A2") == 2


# ---------------------------------------------------------------- static mode reads no record file
def test_static_mode_doesnt_read_the_review_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "s").mkdir()
    r = Repo(tmp_path / "s", 'version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\n'
                            'Reviewed-by = "J"\nAI-Review = "A0"\n')
    r.write("reviews/notes.toml", ['title = "notes"'])
    r.write("a.py", ["a"])
    r.commit("s")
    assert load(r.d).review_attestations == []
    code, out = r.cli("lint")
    assert code == 0 and "count only with [history]" in out, out


# ---------------------------------------------------------------- a wrong landed record can be deleted
def test_a_change_may_delete_a_record_that_names_nothing(repo, tmp_path):
    repo.write("reviews/old.toml", ['[[attestations]]\ncommit = "deadbee"\nAI-Review = "A1"\n'
                                    'AI-Reviewed-by = "M, new session"\nAI-Review-Findings = "none"'])
    repo.commit("old\n\n" + D0)
    assert repo.cli("lint")[0] == 1
    repo.g("switch", "-qc", "drop")
    (repo.d / "reviews/old.toml").unlink()
    repo.commit("drop the wrong record")
    desc = tmp_path / "d.md"
    desc.write_text(D0)
    code, out = repo.cli("lint", "--declare-from", str(desc), "--base", "main")
    assert code == 0, out


# ---------------------------------------------------------------- badge --commits as lint
def test_badge_commits_counts_a_corrected_commit_without_an_ai_review_as_a0(repo, tmp_path):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\nAI-Generation: G0\n")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H1"\nReviewed-by = "Jane"\n')
    repo.commit("correct\n\n" + D0)
    code, out = repo.cli("badge", "--commits", "--out", str(tmp_path / "b"))
    assert code == 0, out
    assert "unknown" not in json.loads((tmp_path / "b" / "ai-review.json").read_text())["message"]


# ---------------------------------------------------------------- attestation paths
@pytest.mark.parametrize("path", ["/etc/passwd", "../x.py", "src/../x.py", "src/", "a//b.py", "./"])
def test_an_attestation_path_is_one_file_of_the_project(tmp_path, path):
    (tmp_path / "SIGNOFF.toml").write_text(TOML + f'[[attestations]]\npath = "{path}"\nblob = "{"0" * 40}"\n'
                                           'Human-Review = "H1"\nReviewed-by = "J"\n')
    with pytest.raises(ConfigError, match="path of one file"):
        load(tmp_path)
