"""A gate file that says inherit = "required" while the organisation's default isn't found fails every proposal that
keeps it (0.41.0, GPT Sol's second finding of the review of 0.40.0). Since 0.61.0 a pull request is judged by the gate
file it leaves, so one that sets inherit aside or deletes the file repairs it, and Protection reports the change. A
default that can't be reached stops the check."""
import pytest

from aisignoff import gate, prbody
from pr_check import check_pr, protected
from test_gate import CATCH_ALL
from test_review_038_gate_file import change_gate, gh_stub
from test_reviews_0331 import D0, GATE, desc, repo  # noqa: F401

REQUIRED = 'version = 1\ninherit = "required"\n' + CATCH_ALL


def required_landed(repo, tmp_path, monkeypatch):
    gh_stub(tmp_path, monkeypatch, signed_in=False)
    repo.g("remote", "add", "origin", "https://forge.example.invalid/owner/repo.git")
    repo.write(".github/aisignoff-gate.toml", [REQUIRED])
    repo.commit("gate\n\n" + D0)
    gate._org_cache.clear()


@pytest.mark.parametrize("inherit", ["false", "true"])
def test_a_change_that_sets_inherit_aside_repairs_it(repo, tmp_path, monkeypatch, inherit):
    required_landed(repo, tmp_path, monkeypatch)
    change_gate(repo, REQUIRED.replace('inherit = "required"', f"inherit = {inherit}"), "repair")
    assert protected(repo, desc(tmp_path)) == (0, 1, [".github/aisignoff-gate.toml"])


def test_a_change_that_deletes_a_gate_file_requiring_a_missing_default_repairs_it(repo, tmp_path, monkeypatch):
    required_landed(repo, tmp_path, monkeypatch)
    repo.g("switch", "-qc", "repair")
    repo.g("rm", "-q", ".github/aisignoff-gate.toml")
    repo.commit("delete the gate file")
    assert protected(repo, desc(tmp_path)) == (0, 1, [".github/aisignoff-gate.toml"])


def test_a_change_that_keeps_requiring_it_fails(repo, tmp_path, monkeypatch):
    required_landed(repo, tmp_path, monkeypatch)
    change_gate(repo, REQUIRED + "\n# a comment\n", "other")
    code, out = check_pr(repo, desc(tmp_path))
    assert code == 1 and 'inherit = "required"' in out, out
    # and a change that doesn't touch the gate file
    repo.g("switch", "-q", "main")
    repo.g("switch", "-qc", "plain")
    repo.write("b.py", ["b"])
    repo.commit("b")
    code, out = check_pr(repo, desc(tmp_path))
    assert code == 1 and 'inherit = "required"' in out, out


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
