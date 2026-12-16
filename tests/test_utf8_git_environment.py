"""TOML is UTF-8 even when Git preserves arbitrary path bytes; Git paths remain literal."""
import os
from pathlib import Path

import pytest

from aisignoff import gate, prbody
from aisignoff.config import ConfigError, load_text
from aisignoff.history import HistoryError, _git, git_env
from aisignoff.review_history import folder_at
from test_ai_reviews_since import D0, TOML, repo  # noqa: F401
from test_gate import CATCH_ALL, RANKING


def test_historical_utf8_is_checked_only_when_read(repo):
    config = repo.d / "SIGNOFF.toml"
    config.write_bytes(TOML.encode() + b"\n# invalid UTF-8: \xff\n")
    bad = repo.commit("invalid config\n\n" + D0)
    config.write_text(TOML)
    repo.commit("correct config\n\n" + D0)
    with pytest.raises(HistoryError, match="can't be read"):
        folder_at(repo.d, bad)  # Git fallback, not the batched reader
    code, out = repo.cli("report", "--json")  # batched historical reader
    assert code == 2 and bad in out
    config.write_text(TOML + f'review-dir-at.{bad} = "reviews"\n')
    code, out = repo.cli("report", "--json")
    assert code == 0, out  # explicit repair need not read the broken TOML


def test_reset_skips_unreadable_utf8_before_cutoff(repo):
    config = repo.d / "SIGNOFF.toml"
    config.write_bytes(TOML.encode() + b"\n# invalid UTF-8: \xff\n")
    repo.commit("invalid config\n\n" + D0)
    config.write_text(TOML)
    cutoff = repo.commit("correct config\n\n" + D0)
    config.write_text(TOML + f'ai-reviews-since = "{cutoff}"\n')
    code, out = repo.cli("report", "--json")
    assert code == 0, out


def test_text_configuration_rejects_surrogateescaped_bytes():
    with pytest.raises(ConfigError, match="not UTF-8"):
        load_text('version = 4\n# bad \udcff\n', Path('SIGNOFF.toml'))
    assert load_text('version = 4\n# café\n', Path('SIGNOFF.toml'))


def test_repo_gate_rejects_invalid_utf8_in_both_trees(repo):
    path = repo.d / gate.FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((RANKING + CATCH_ALL).encode() + b"\n# bad \xff\n")
    bad = repo.commit("invalid gate\n\n" + D0)
    with pytest.raises(gate.GateError, match="not UTF-8"):
        gate.load(repo.d, bad)
    with pytest.raises(gate.GateError, match="not UTF-8"):
        gate.load(repo.d, None)
    code, out = repo.cli("template")
    assert code == 2 and "UTF-8" in out and "Traceback" not in out


def test_invalid_organisation_gate_fails_closed_even_for_init(repo, monkeypatch):
    monkeypatch.setattr(gate, "_org_where", lambda root: ("github.com", "example"))
    monkeypatch.setattr(prbody, "fetch_github", lambda *args: (RANKING + CATCH_ALL).encode() + b"\n# bad \xff\n")
    gate._org_cache.clear()
    try:
        with pytest.raises(gate.DefaultNotUnderstood, match="not UTF-8"):
            gate.rules(repo.d, None)
        text, note = gate.init_text(repo.d)
        assert "couldn't be read" in note
        assert '# [[develop]]' in text
    finally:
        gate._org_cache.clear()


@pytest.mark.parametrize("name", ["GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS"])
def test_git_pathspec_environment_keeps_names_literal(repo, monkeypatch, name):
    repo.write("literal[1].py", ["content"])
    repo.commit("literal filename\n\n" + D0)
    monkeypatch.setenv(name, "1")
    assert name not in git_env() and os.environ[name] == "1"
    assert "literal[1].py" in _git(repo.d, "ls-tree", "-z", "HEAD", "--", "literal[1].py")
    code, out = repo.cli("guide", "--base", "HEAD", "--role", "dev")
    assert code == 0, out


def test_ignored_record_pattern_still_applies_with_pathspec_environment(repo, monkeypatch):
    repo.write(".gitignore", ["reviews/*.toml"])
    repo.commit("ignore reviews\n\n" + D0)
    monkeypatch.setenv("GIT_NOGLOB_PATHSPECS", "1")
    code, out = repo.cli("attest", "f.py", "-a", "A1", "--ai-reviewed-by", "GPT Sol (OpenAI), new session",
                         "--findings", "none", "--to", "reviews/local.toml")
    assert code == 2 and "git ignores" in out
