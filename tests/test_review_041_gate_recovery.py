"""The gate's recovery by a pull request (0.41.0, GPT Sol's second finding of the review of 0.40.0): when the base
branch's gate file can't be used, a change that deletes it is checked without it, as one that replaces it by a valid
one is checked with its own. Since 0.43.0 that holds for the repository's own file only: a gate file that says
inherit = "required" while the organisation's default isn't found stops every check (exit code 2), also a change that
sets inherit aside or deletes the file, and so does a default that can't be reached."""
import pytest

from aisignoff import gate, prbody
from test_gate import CATCH_ALL
from test_review_038_gate_file import BROKEN, change_gate, gh_stub, landed_broken
from test_reviews_0331 import D0, GATE, desc, repo  # noqa: F401

REQUIRED = 'version = 1\ninherit = "required"\n' + CATCH_ALL


def test_a_change_that_deletes_a_broken_gate_file_is_checked_without_it(repo, tmp_path):
    landed_broken(repo)
    repo.g("switch", "-qc", "repair")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("delete the broken gate file")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0, out
    assert "can't be used" in out and "deletes its .github/aisignoff-gate.toml, so it is checked with the built-in " \
        "rules" in out, out


def test_the_built_in_rules_ask_what_no_gate_asks(repo, tmp_path):
    # deleted, the change is judged as without a gate file: the hard rules only
    landed_broken(repo)
    repo.g("switch", "-qc", "repair")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.write("src/s.py", ["s"])
    repo.commit("delete the broken gate file, and a line under src/")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0, out


def required_landed(repo, tmp_path, monkeypatch):
    gh_stub(tmp_path, monkeypatch, signed_in=False)
    repo.g("remote", "add", "origin", "https://forge.example.invalid/owner/repo.git")
    repo.write(".github/aisignoff-gate.toml", [REQUIRED])
    repo.commit("gate\n\n" + D0)
    gate._org_cache.clear()


@pytest.mark.parametrize("inherit", ["false", "true"])
def test_a_change_that_sets_inherit_aside_stops_too(repo, tmp_path, monkeypatch, inherit):
    # since 0.43.0: "not found" is also what a token without access gets, and "required" exists to stop then
    required_landed(repo, tmp_path, monkeypatch)
    change_gate(repo, REQUIRED.replace('inherit = "required"', f"inherit = {inherit}"), "repair")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and 'inherit = "required"' in out and "checked with its own" not in out, out


def test_a_change_that_deletes_a_gate_file_requiring_a_missing_default_stops(repo, tmp_path, monkeypatch):
    required_landed(repo, tmp_path, monkeypatch)
    repo.g("switch", "-qc", "repair")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("delete the gate file")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and 'inherit = "required"' in out, out


def test_a_change_that_keeps_requiring_it_stops_the_check(repo, tmp_path, monkeypatch):
    required_landed(repo, tmp_path, monkeypatch)
    change_gate(repo, REQUIRED + "\n# a comment\n", "other")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and 'inherit = "required"' in out, out
    # and a change that doesn't touch the gate file
    repo.g("switch", "-q", "main")
    repo.g("switch", "-qc", "plain")
    repo.write("b.py", ["b"])
    repo.commit("b")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 2 and 'inherit = "required"' in out, out


def test_a_default_that_cant_be_reached_stops_the_check(repo, monkeypatch):
    repo.g("remote", "add", "origin", "https://github.com/owner/repo.git")
    repo.write(".github/aisignoff-gate.toml", [REQUIRED])
    repo.commit("gate\n\n" + D0)
    change_gate(repo, REQUIRED.replace('inherit = "required"', "inherit = false"), "repair")

    def unreachable(*_):
        raise prbody.Unreachable("no network")

    def missing(*_):
        return None

    gate._org_cache.clear()
    with pytest.raises(gate.DefaultUnreadable) as e:
        gate.load(repo.d, "main", fetch=unreachable)
    assert not isinstance(e.value, gate.DefaultMissing) and "no network" in str(e.value)
    gate._org_cache.clear()
    with pytest.raises(gate.DefaultMissing):  # since 0.43.0: a missing required default stops it too
        gate.load(repo.d, "main", fetch=missing)
    gate._org_cache.clear()


def test_a_broken_replacement_of_a_broken_file_fails_the_change(repo, tmp_path):
    # since 0.43.0 (exit code 1): the change's file can't be used either, which is the change's to correct
    landed_broken(repo)
    change_gate(repo, BROKEN + "\n[[develop]\n", "repair")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "the change's .github/aisignoff-gate.toml can't be used" in out, out
