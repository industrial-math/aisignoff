"""The findings of the two independent reviews of 0.30.0: the check of a pull request without --base, and the
description's findings line left empty in report --json."""
import json

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Alice\nAI-Review: A0\n"
TOML = "version = 4\n[history]\nenabled = true\n"


@pytest.fixture
def attested(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    repo = Repo(tmp_path / "r", TOML)
    repo.write("a.py", ["a", "b"])
    repo.commit("init\n\n" + DECL)
    blob = repo.g("rev-parse", "HEAD:a.py")
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'\n[[attestations]]\npath = "a.py"\nblob = "{blob}"\n'
                                         'Human-Review = "H3"\nReviewed-by = "Bob"\n')
    repo.commit("attest\n\n" + DECL)
    desc = tmp_path / "d.md"
    desc.write_text("PR\n\n" + DECL)
    return repo, desc


# ---------------------------------------------------------------- the check without --base
def test_without_base_the_check_still_refuses_a_protected_change_and_a_removed_record(attested):
    repo, desc = attested
    repo.g("switch", "-qc", "pr")
    (repo.d / "SIGNOFF.toml").write_text(TOML.replace("version = 4\n", 'version = 4\nexclude = ["a.py"]\n'))
    repo.write("b.py", ["c"])
    repo.commit("pr")
    code, out = repo.cli("lint", "--declare-from", str(desc), "--author", "Alice")
    assert code == 1 and "alters exclude" in out and "removes SIGNOFF.toml [[attestations]] entry 1" in out


def test_without_base_the_check_refuses_a_rewritten_record(attested):
    repo, desc = attested
    repo.g("switch", "-qc", "pr2")
    text = (repo.d / "SIGNOFF.toml").read_text().replace('Reviewed-by = "Bob"', 'Reviewed-by = "Mallory"')
    (repo.d / "SIGNOFF.toml").write_text(text)
    repo.commit("rewrite the record")
    code, out = repo.cli("lint", "--declare-from", str(desc), "--author", "Alice")
    assert code == 1 and "which still covers lines" in out


# ---------------------------------------------------------------- an empty findings line is no findings line
def test_an_empty_findings_line_is_null_in_report_json(attested, tmp_path):
    repo, _ = attested
    desc = tmp_path / "e.md"
    desc.write_text("PR\n\n" + DECL + "AI-Review-Findings: \n")
    code, out = repo.cli("report", "--json", "--declare-from", str(desc), "--author", "Alice")
    assert code == 0, out
    assert json.loads(out)["pull_request"]["AI-Review-Findings"] is None
