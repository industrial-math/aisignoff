"""A binding check validates the gate a first history adoption leaves."""

import os

import pytest

from test_review_018 import HIST, Repo, no_ci  # noqa: F401
from test_reviews_0331 import D0, desc

GATE = ".github/aisignoff-gate.toml"
RULES = 'version = 1\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n'


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    repo = Repo(root, 'version = 4\n')
    repo.g("rm", "SIGNOFF.toml")
    repo.write("f", ["base"])
    repo.commit("configuration-free target\n\n" + D0)
    return repo


def adopt(repo, gate, body="adopt history"):
    repo.g("switch", "-qc", "adopt")
    repo.write("SIGNOFF.toml", [HIST])
    repo.write(GATE, [gate])
    repo.commit(body)


def check(repo, tmp_path, *options, body=D0):
    return repo.cli("lint", "--declare-from", desc(tmp_path, body), "--base", "main", *options)


@pytest.mark.parametrize("static_target", [False, True])
def test_an_invalid_proposed_gate_names_the_file(repo, tmp_path, static_target):
    if static_target:
        repo.write("SIGNOFF.toml", ["version = 4"])
        repo.commit("static target")
    adopt(repo, "broken = [")
    options = ["--allow-protected-change"] if static_target else []
    code, out = check(repo, tmp_path, *options)
    assert code == 1 and f"the change's {GATE}" in out and "invalid TOML" in out, out


def test_a_gate_already_invalid_on_the_target_stops_adoption(repo, tmp_path):
    repo.write(GATE, ["broken = ["])
    repo.commit("invalid target gate")
    adopt(repo, RULES + "min-tier = 0")
    code, out = check(repo, tmp_path)
    assert code == 2 and GATE in out and "default branch" in out, out


@pytest.mark.parametrize(("http_error", "exit_code", "message"), [
    ("HTTP 404", 1, "can't be found"),
    ("HTTP 503", 2, "can't be read"),
])
def test_a_default_required_by_the_proposed_gate(repo, tmp_path, monkeypatch, http_error, exit_code, message):
    # The target uses standalone rules. Only the proposed rules look up the organisation's gate.
    repo.write(GATE, ["inherit = false\n" + RULES])
    repo.commit("standalone target gate")
    repo.g("remote", "add", "origin", "https://example.org/acme/app.git")
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\n"
                  'if [ "$1" = auth ]; then echo test-token; exit 0; fi\n'
                  f'echo "gh: ({http_error})" >&2; exit 1\n')
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    adopt(repo, 'inherit = "required"\n' + RULES)
    code, out = check(repo, tmp_path, body="AI-Generation: G0\nHuman-Review: H1\n")
    assert code == exit_code and GATE in out and message in out, out
