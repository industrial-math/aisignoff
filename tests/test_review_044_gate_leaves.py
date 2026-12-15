"""The gate's rules that a change leaves (0.44.0, GPT Sol's second and sixth finding of the review of 0.43.0): the
check of a gate file a change brings covers what the change leaves. A change that deletes the repository's gate file,
or replaces it, fails (exit code 1) when the rules after it (the new file or none, with the organisation's default as
read now) have no catch-all rule of each kind, so the state "no gate file, and a default without a catch-all" can't be
reached by a pull request. The file a change brings is read from its tip, as committed. Since 0.45.0 the gate file is a
protected setting: this is the one check of a change of it that --allow-protected-change lets through."""
import os
import stat

import pytest

from aisignoff import gate
from test_reviews_0331 import D0, desc, repo  # noqa: F401

DEVELOP = '[[develop]]\npath = "**"\n'
REVIEW = '[[review]]\npath = "**"\n'


@pytest.fixture
def org(repo, tmp_path, monkeypatch):
    """The organisation acme's default, served by a gh on PATH from the file this returns."""
    served = tmp_path / "org-gate.toml"
    stub = tmp_path / "bin" / "gh"
    stub.parent.mkdir(exist_ok=True)
    stub.write_text("#!/bin/sh\n"
                    'if [ "$1" = auth ]; then echo token; exit 0; fi\n'
                    'for a in "$@"; do last=$a; done\n'
                    f'if [ "$last" = repos/acme/.github/contents/aisignoff/gate.toml ] && [ -f {served} ]; then '
                    f"cat {served}; exit 0; fi\n"
                    'echo "gh: Not Found (HTTP 404)" >&2; exit 1\n')
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{stub.parent}{os.pathsep}{os.environ['PATH']}")
    repo.g("remote", "add", "origin", "https://github.com/acme/app.git")
    gate._org_cache.clear()
    yield served
    gate._org_cache.clear()


def with_gate_file(repo, text):
    repo.write(".github/aisignoff-gate.toml", [text])
    repo.commit("gate\n\n" + D0)


# ---------------------------------------------------------------- the rules a change leaves
def test_deleting_the_file_that_holds_a_catch_all_fails(repo, org, tmp_path):
    org.write_text("version = 1\n" + DEVELOP)
    with_gate_file(repo, "version = 1\n" + REVIEW)
    repo.g("switch", "-qc", "drop")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("delete the gate file")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 1, out
    assert "deletes .github/aisignoff-gate.toml" in out and 'no [[review]] rule for path = "**"' in out, out


def test_deleting_it_passes_when_the_default_has_both(repo, org, tmp_path):
    org.write_text("version = 1\n" + DEVELOP + REVIEW)
    with_gate_file(repo, "version = 1\n" + REVIEW)
    repo.g("switch", "-qc", "drop")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("delete the gate file")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 0, out


def test_deleting_it_without_a_default_passes(repo, tmp_path):
    # no organisation: the built-in rules apply after it
    with_gate_file(repo, "version = 1\ninherit = false\n" + DEVELOP + REVIEW)
    repo.g("switch", "-qc", "drop")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("delete the gate file")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 0, out


def test_a_replacement_without_the_catch_all_fails(repo, org, tmp_path):
    org.write_text("version = 1\n" + DEVELOP)
    with_gate_file(repo, "version = 1\n" + REVIEW)
    repo.g("switch", "-qc", "replace")
    repo.write(".github/aisignoff-gate.toml", ["version = 1", '[[review]]', 'path = "src/**"'])
    repo.commit("a narrower gate file")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 1 and "can't be used as the gate's rules" in out, out


def test_the_gate_file_is_read_from_the_commits(repo, tmp_path):
    # GPT Sol's gate-worktree.sh: an unusable committed replacement corrected only in the work tree still fails
    with_gate_file(repo, "version = 1\ninherit = false\n" + DEVELOP + REVIEW)
    repo.g("switch", "-qc", "replace")
    repo.write(".github/aisignoff-gate.toml", ["version = 1", "inherit = false", "unknown-key = true", DEVELOP, REVIEW])
    repo.commit("an unusable gate file")
    repo.write(".github/aisignoff-gate.toml", ["version = 1", "inherit = false", DEVELOP, REVIEW])
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 1 and "clean checkout" in out, out
    repo.g("restore", ".github/aisignoff-gate.toml")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 1 and "unknown-key" in out, out
