"""An organisation's default this release can't read (0.44.0, Claude Opus's first finding of the review of 0.43.0):
a default that is read but not understood (a key or kind of rule this release doesn't know, a higher version) stops the
check (exit code 2) for every pull request, also one that brings its own gate file with inherit = false: no pull
request chooses its own rules because of it, and the way out is the maintainer's. The message names the organisation's
file and says that a newer aisignoff is needed."""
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


# ---------------------------------------------------------------- a default this release doesn't understand
FUTURE = "version = 1\n" + DEVELOP + REVIEW + '[[future-rule]]\npath = "**"\n'


@pytest.mark.parametrize("default", [FUTURE, "version = 2\n" + DEVELOP + REVIEW,
                                     "version = 1\n" + DEVELOP + REVIEW + "future-key = 1\n"])
def test_a_default_that_isnt_understood_stops_every_pull_request(repo, org, tmp_path, default):
    org.write_text(default)
    repo.g("switch", "-qc", "plain")
    repo.write("b.py", ["b"])
    repo.commit("b")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2, out
    assert "acme/.github: aisignoff/gate.toml" in out and "newer aisignoff" in out, out


def test_a_pull_request_that_sets_inherit_aside_stops_too(repo, org, tmp_path):
    # the repository's own file was usable before; the default changed. Its way out is the maintainer's
    org.write_text("version = 1\n" + DEVELOP + REVIEW)
    with_gate_file(repo, "version = 1\ninherit = true\n")
    org.write_text(FUTURE)
    gate._org_cache.clear()
    repo.g("switch", "-qc", "own")
    repo.write(".github/aisignoff-gate.toml", ["version = 1", "inherit = false", DEVELOP, REVIEW])
    repo.commit("own rules")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and "newer aisignoff" in out and "checked with its own" not in out, out


def test_a_commit_to_the_default_branch_is_the_way_out(repo, org, tmp_path):
    org.write_text(FUTURE)
    with_gate_file(repo, "version = 1\ninherit = false\n" + DEVELOP + REVIEW)
    repo.g("switch", "-qc", "plain")
    repo.write("b.py", ["b"])
    repo.commit("b")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0, out


def test_an_unknown_key_of_a_rule_says_a_newer_aisignoff_may_know_it(repo, org, tmp_path):
    org.write_text("version = 1\n" + DEVELOP + REVIEW + 'max-findings = "minor"\n')
    with pytest.raises(gate.DefaultNotUnderstood) as e:
        gate.load(repo.d, "main")
    assert "max-findings" in str(e.value) and "newer aisignoff" in str(e.value)
