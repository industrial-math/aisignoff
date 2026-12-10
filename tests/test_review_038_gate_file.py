"""0.38.0, the review of 0.37.0 for 1.0 (interface 1 and 7): the check before the merge parses the gate file a change
brings, a change that replaces a gate file the default branch can't read is judged with its own, and a remote on a
host other than github.com without gh signed in to it has no organisation's default."""
import os
import stat

import pytest

from aisignoff import gate, prbody
from test_gate import CATCH_ALL, RANKING
from test_reviews_0331 import D0, GATE, desc, repo  # noqa: F401

BROKEN = GATE + '\n[[reviw]]\npath = "x/**"\n'


def gated(repo):
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.commit("gate\n\n" + D0)


def change_gate(repo, text, branch="gate"):
    repo.g("switch", "-qc", branch)
    repo.write(".github/aisignoff-gate.toml", [text])
    repo.commit("gate change")


# ---------------------------------------------------------------- an invalid gate file is an error of the change
@pytest.mark.parametrize("text,what", [
    (GATE + "\n[[develop]\n", "invalid TOML"),
    (BROKEN, "unknown key(s) reviw"),
    (GATE.replace("version = 1", "version = 2"), "needs a newer aisignoff"),
    (GATE + '\n[[review]]\npath = "x/**"\nmax-findings = "minor"\n', "unknown key(s) max-findings"),
    (GATE.replace('[[review]]\npath = "**"', '[[review]]\npath = "./**"'), 'rule for path = "**"'),
])
def test_a_change_that_brings_an_invalid_gate_file_fails(repo, tmp_path, text, what):
    gated(repo)
    change_gate(repo, text)
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and ".github/aisignoff-gate.toml" in out and what in out, out


def test_a_valid_change_of_the_gate_file_is_still_judged_by_the_base(repo, tmp_path):
    gated(repo)
    change_gate(repo, GATE.replace('min-ai = "A1"', ""))
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0 and "checked with the default branch's" in out, out


def test_a_change_that_adds_a_gate_file_without_catch_all_rules_fails(repo, tmp_path):
    change_gate(repo, RANKING + '\n[[develop]]\npath = "src/**"\nmin-tier = 0\n')
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and 'rule for path = "**"' in out, out


# ---------------------------------------------------------------- the way out of a gate file that landed broken
def landed_broken(repo):
    # a direct commit on the default branch: the check before the merge would refuse it now
    repo.write(".github/aisignoff-gate.toml", [BROKEN])
    repo.commit("broken gate\n\n" + D0)


def test_a_broken_gate_file_on_the_default_branch_stops_the_check(repo, tmp_path):
    landed_broken(repo)
    repo.g("switch", "-qc", "other")
    repo.write("b.py", ["b"])
    repo.commit("b")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and "reviw" in out, out


def test_the_change_that_repairs_it_is_judged_with_its_own_gate_file(repo, tmp_path):
    landed_broken(repo)
    change_gate(repo, GATE, "repair")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0 and "checked with its own" in out and "the next ones with the new rules" not in out, out
    # its own rules apply to it: a line of src/ needs the review its min-ai asks for
    repo.write("src/s.py", ["s"])
    repo.commit("s")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "A1" in out, out


def test_a_repair_that_is_broken_too_fails_the_change(repo, tmp_path):
    # since 0.43.0 (exit code 1, contract 6.7): the change's own file can't be used, and the check says why
    landed_broken(repo)
    change_gate(repo, GATE + "\n[[develop]\n", "repair")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "reviw" in out and "the change's .github/aisignoff-gate.toml can't be used" in out \
        and "invalid TOML" in out, out


def test_plain_lint_never_reads_the_gate_file(repo):
    landed_broken(repo)
    assert repo.cli("lint")[0] == 0


# ---------------------------------------------------------------- a remote that isn't GitHub
def gh_stub(tmp_path, monkeypatch, signed_in: bool):
    """A gh that is signed in to no host (or to every host), and records what it was asked."""
    log = tmp_path / "gh.log"
    stub = tmp_path / "bin" / "gh"
    stub.parent.mkdir(exist_ok=True)
    stub.write_text(f"#!/bin/sh\necho \"$@\" >> {log}\n"
                    + ('if [ "$1" = auth ]; then echo token; exit 0; fi\n' if signed_in else
                       'if [ "$1" = auth ]; then echo "no oauth token" >&2; exit 1; fi\n')
                    + "echo 'error connecting' >&2\nexit 1\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{stub.parent}{os.pathsep}{os.environ['PATH']}")
    return log


def test_a_host_without_gh_signed_in_to_it_has_no_default(repo, tmp_path, monkeypatch):
    log = gh_stub(tmp_path, monkeypatch, signed_in=False)
    repo.g("remote", "add", "origin", "https://forge.example.invalid/owner/repo.git")
    repo.write("b.py", ["b"])
    repo.g("switch", "-qc", "b")
    repo.commit("b")
    gate._org_cache.clear()
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0, out
    # no request to the host: only gh's own login was looked at
    assert all(line.startswith("auth token") for line in log.read_text().splitlines()), log.read_text()


def test_required_stays_an_error_on_such_a_host(repo, tmp_path, monkeypatch):
    gh_stub(tmp_path, monkeypatch, signed_in=False)
    repo.g("remote", "add", "origin", "https://forge.example.invalid/owner/repo.git")
    repo.write(".github/aisignoff-gate.toml", ['version = 1\ninherit = "required"\n' + CATCH_ALL])
    repo.commit("gate\n\n" + D0)
    repo.g("switch", "-qc", "b")
    repo.write("b.py", ["b"])
    repo.commit("b")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and 'inherit = "required"' in out and "forge.example.invalid" in out, out


def test_a_host_with_gh_signed_in_to_it_is_asked(tmp_path, monkeypatch):
    log = gh_stub(tmp_path, monkeypatch, signed_in=True)
    with pytest.raises(prbody.Unreachable):
        prbody.fetch_github("forge.example.invalid", "owner/.github", "aisignoff/gate.toml", True)
    assert any(line.startswith("api") for line in log.read_text().splitlines())


def test_pr_body_on_such_a_host_falls_back_to_the_built_in_template(repo, tmp_path, monkeypatch):
    gh_stub(tmp_path, monkeypatch, signed_in=False)
    repo.g("remote", "add", "origin", "https://forge.example.invalid/owner/repo.git")
    code, out = repo.cli("pr-body")
    assert code == 0 and "AI-Generation:" in out and "forge.example.invalid" in out, out
