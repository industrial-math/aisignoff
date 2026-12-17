"""The findings of the two independent reviews of 0.30.0: the records of SIGNOFF.toml under the check of a pull request, and the
description's findings line left empty in report --json."""
import json

import pytest

from pr_check import check_pr, pr_report, proposal_result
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


# ---------------------------------------------------------------- the records of SIGNOFF.toml
def test_the_check_refuses_a_removed_record_next_to_a_protected_change(attested):
    repo, desc = attested
    repo.g("switch", "-qc", "pr")
    (repo.d / "SIGNOFF.toml").write_text(TOML.replace("version = 4\n", 'version = 4\nexclude = ["a.py"]\n'))
    repo.write("b.py", ["c"])
    repo.commit("pr")
    result = proposal_result(repo, desc, author="Alice")
    code, out = result["candidate"]["status"], result["candidate"]["output"]
    assert result["protection"]["changes"] == ["SIGNOFF.toml"]
    assert code == 1 and "removes SIGNOFF.toml [[attestations]] entry 1" in out


def test_the_check_refuses_a_rewritten_record(attested):
    repo, desc = attested
    repo.g("switch", "-qc", "pr2")
    text = (repo.d / "SIGNOFF.toml").read_text().replace('Reviewed-by = "Bob"', 'Reviewed-by = "Mallory"')
    (repo.d / "SIGNOFF.toml").write_text(text)
    repo.commit("rewrite the record")
    code, out = check_pr(repo, str(desc), author="Alice")
    assert code == 1 and "which still covers lines" in out


# ---------------------------------------------------------------- an empty findings line is no findings line
def test_an_empty_findings_line_is_null_in_report_json(attested, tmp_path):
    repo, _ = attested
    desc = tmp_path / "e.md"
    desc.write_text("PR\n\n" + DECL + "AI-Review-Findings: \n")
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["c"])
    repo.commit("pr")
    assert pr_report(repo, desc, author="Alice")["pull_request"]["AI-Review-Findings"] is None


# ---------------------------------------------------------------- the core review
BASE = ('version = 4\n\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\n'
        'Reviewed-by = "Jane Doe"\n\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H0\nAI-Review: A0\nReviewed-by: Jane Doe\n"


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "c").mkdir()
    repo = Repo(tmp_path / "c", BASE)
    repo.write("f.py", [str(n) for n in range(1, 9)])
    repo.commit("add f\n\n" + D0)
    return repo


def test_a_record_of_side_only_content_can_be_removed_after_merge(core, tmp_path):
    repo = core
    repo.g("switch", "-qc", "feat")
    repo.write("f.py", ["1", "two", "3", "4", "5", "6", "7", "8"])
    pr_head = repo.commit("edit line 2")
    repo.g("switch", "-q", "main")
    repo.write("f.py", ["1", "2", "3", "4", "5", "6", "seven", "8"])
    repo.commit("main edits line 7\n\n" + D0)
    repo.g("merge", "-q", "--no-ff", "feat", "-m", "Merge pull request #1\n\n" + D0)
    code, out = repo.cli("attest", "f.py", "--at", pr_head, "-H", "H3", "--reviewed-by", "Jane Doe")
    assert code == 2 and "no matching snapshot" in out, out
    blob = repo.g("rev-parse", f"{pr_head}:f.py")
    (repo.d / "SIGNOFF.toml").write_text(BASE + f'\n[[attestations]]\npath = "f.py"\nblob = "{blob}"\n'
                                       'Human-Review = "H3"\nReviewed-by = "Jane Doe"\n')
    repo.commit("legacy review of the side version\n\n" + D0)
    repo.g("switch", "-qc", "drop")
    (repo.d / "SIGNOFF.toml").write_text(BASE)
    repo.commit("remove the attestation")
    desc = tmp_path / "d.md"
    desc.write_text(D0)
    code, out = check_pr(repo, str(desc))
    assert code == 0, out


def test_an_attestation_squashed_away_counts_for_no_line_and_can_go(core, tmp_path):
    repo = core
    repo.g("switch", "-qc", "feat")
    repo.write("f.py", ["1", "two", "3", "4", "5", "6", "7", "8"])
    repo.commit("edit")
    code, out = repo.cli("attest", "f.py", "-H", "H2", "--reviewed-by", "Jane Doe")
    assert code == 0, out
    repo.commit("attest f.py as it is in the pull request")
    repo.g("switch", "-q", "main")
    repo.write("f.py", ["1", "2", "3", "4", "5", "6", "seven", "8"])
    repo.commit("main edits line 7\n\n" + D0)
    repo.g("merge", "-q", "--squash", "feat")
    repo.g("commit", "-qm", "Feature (#1)\n\n" + D0)
    code, out = repo.cli("lint")
    assert code == 0 and "counts for no line" in out  # a warning, not an error that nothing could clear
    code, out = repo.cli("gc")
    assert code == 0 and "deleted SIGNOFF.toml [[attestations]] entry 1" in out


def test_gc_keeps_the_record_of_a_file_under_an_override(core):
    repo = core
    sha = repo.g("rev-parse", "HEAD")
    repo.write("reviews/r.md", ["r"])
    repo.write("reviews/r.toml", [f'[[attestations]]\ncommit = "{sha}"\npath = "f.py"\nAI-Review = "A2"\n'
                                  'AI-Reviewed-by = "GPT Sol 6.2 (OpenAI), reviews/r.md"\nAI-Review-Findings = "critical"'])
    repo.commit("review of f.py\n\n" + D0)
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write('\n[[annotations]]\npath = "f.py"\nprecedence = "override"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
                 'Reviewed-by = "Jane Doe"\n')
    repo.commit("f.py as a whole for now\n\n" + D0)
    code, out = repo.cli("gc")
    assert code == 0 and "Nothing to delete" in out


def test_a_correction_is_judged_on_the_axes_it_sets_only(core, tmp_path):
    repo = core
    repo.write("g.py", ["x"])
    # a landed commit whose AI review the word checks would call a self-review
    sha = repo.commit("g\n\nAI-Generation: G3\nAssisted-by: Claude Opus 5.5 (Anthropic)\nHuman-Review: H0\n"
                      "Reviewed-by: Jane Doe\nAI-Review: A2\nAI-Reviewed-by: Claude Opus 5.5 (Anthropic), r.md\n"
                      "AI-Review-Findings: none\n")
    repo.g("switch", "-qc", "correct")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H2"\nReviewed-by = "Jane Doe"\n')
    repo.commit("correct the human review")
    desc = tmp_path / "d.md"
    desc.write_text(D0)
    code, out = check_pr(repo, str(desc))
    assert code == 0, out


def test_a_repository_setting_of_log_showroot_changes_no_level(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "s").mkdir()
    repo = Repo(tmp_path / "s", BASE)
    (repo.d / "b.bin").write_bytes(b"\0binary")  # in the root commit, which log shows only with showRoot
    repo.g("add", "-A")
    repo.g("commit", "-q", "--amend", "-m", "root\n\n" + D0.replace("G0", "G3\nAssisted-by: M").replace("H0", "H2"))
    repo.g("config", "log.showRoot", "false")
    code, out = repo.cli("report", "--json")
    f = next(x for x in json.loads(out)["files"] if x["path"] == "b.bin")
    assert f["AI-Generation"] == "G3" and f["Human-Review"] == "H2"
