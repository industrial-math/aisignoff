"""Messages that still described the model before 0.37 (0.38.0, the decisions on finding 5 of the contract and
finding 7 of the core logic in the review of 0.37.0): an AI review is recorded in a record file only, never in a pull
request's description; a [[commits]] entry gives two levels; a record file's unknown key names the keys it may have;
without a review folder there is no place for an AI review."""
import pytest

from aisignoff.config import ConfigError, load, parse_record_file
from test_review_018 import HIST, Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"


def test_a_record_files_unknown_key_names_the_keys_it_may_have():
    with pytest.raises(ConfigError) as e:
        parse_record_file('[[attestations]]\ncommit = "self"\nAI-Reveiw = "A1"\n', "r.toml")
    assert "allowed: path, blob, commit, AI-Review, AI-Reviewed-by, AI-Review-Report, AI-Review-Findings" in str(e.value)
    assert "Assisted-by" not in str(e.value)


def test_signoff_toml_says_where_an_ai_review_goes(tmp_path):
    (tmp_path / "SIGNOFF.toml").write_text(HIST.replace('Reviewed-by = ["Dev"]', 'Reviewed-by = ["Dev"]\n'
                                                        'AI-Review = "A1"'))
    with pytest.raises(ConfigError) as e:
        load(tmp_path)
    assert "description" not in str(e.value) and "recorded in a record file of the review folder" in str(e.value)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", ["one"])
    r.commit("base\n\n" + DECL)
    return r


def test_annotate_says_where_an_ai_review_goes(repo):
    code, out = repo.cli("annotate", "a.py", "-g", "G1", "--assisted-by", "M", "-H", "H1", "--reviewed-by", "Dev",
                         "-a", "A1", "--ai-reviewed-by", "N, new session", "--findings", "none")
    assert code == 2 and "description" not in out and "record file of the review folder" in out, out


def test_without_a_review_folder_there_is_no_place_for_an_ai_review(repo):
    (repo.d / "SIGNOFF.toml").write_text(HIST + '\n[review]\ndir = ""\n')
    repo.commit("no review folder\n\n" + DECL)
    code, out = repo.cli("attest", "a.py", "-a", "A1", "--findings", "none", "--ai-reviewed-by", "M, new session")
    assert code == 2 and "no place for one" in out and "description" not in out, out


def test_a_commits_entry_gives_two_levels(repo):
    repo.write("a.py", ["one", "two"])
    sha = repo.commit("undeclared")
    (repo.d / "SIGNOFF.toml").write_text(HIST.replace('enabled = true', 'enabled = true\nundeclared = "error"')
                                         + f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H2"\n'
                                         'Reviewed-by = "Jane"\n')
    repo.commit("correct it\n\n" + DECL)
    code, out = repo.cli("lint")
    assert code == 1 and "give both levels there (generation and human review)" in out, out
