"""The findings of the GPT Sol review of the whole code base before 1.0."""
import gzip
import json
import os
import subprocess
import sys

import pytest

from test_gate import RANKING
from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n"
GATE = RANKING + '''
[[develop]]
path = "**"
min-tier = 2

[[review]]
path = "**"
min-tier = 0

[[review]]
path = "src/**"
min-ai = "A1"
'''


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write(".github/aisignoff-gate.toml", [GATE])
    r.write("a.py", ["a"])
    r.sha = r.commit("init\n\n" + D0)
    return r


def desc(tmp_path, text=D0, name="d.md"):
    d = tmp_path / name
    d.write_text(text)
    return str(d)


def test_a_generation_needs_a_model_also_with_a_ranking(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["x"])
    repo.commit("b")
    text = "AI-Generation: G3\nAssisted-by: ,\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n"
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, text), "--base", "main")
    assert code == 1 and "Assisted-by" in out


def test_a_record_with_a_line_separator_in_its_name_is_a_record(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("a.py", ["changed"])
    repo.write("reviews/r x.toml", [f'[[attestations]]\ncommit = "{repo.sha}"\nAI-Review = "A1"\n'
                                         'AI-Reviewed-by = "Claude Opus 6 (Anthropic), new session"\nAI-Review-Findings = "none"'])
    repo.commit("edit and a record")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "names commit" in out and "a change adds only the record of its own review" in out


def test_which_files_an_override_covers_is_protected(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write('\n[[annotations]]\npath = "a.py"\nprecedence = "override"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
                 'Reviewed-by = "Jane"\n')
    repo.commit("override a.py")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and 'precedence = "override"' in out


def test_a_correction_of_a_commit_off_the_first_parent_history_may_be_deleted(repo, tmp_path):
    repo.g("switch", "-qc", "side")
    repo.write("b.py", ["x"])
    side = repo.commit("side\n\n" + D0)
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "side", "-m", "Merge #1\n\n" + D0)
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{side}"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n')
    repo.commit("a wrong correction\n\n" + D0)
    assert repo.cli("lint")[0] == 1
    repo.g("switch", "-qc", "drop")
    (repo.d / "SIGNOFF.toml").write_text(TOML)
    repo.commit("drop it")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0, out


def test_a_change_that_excludes_a_file_it_edits_must_split_the_maintenance(repo, tmp_path):
    repo.write("src/s.py", ["s"])
    repo.commit("s\n\n" + D0.replace("A0", "A1\nAI-Reviewed-by: Claude Opus 6 (Anthropic), new session\nAI-Review-Findings: none"))
    repo.g("switch", "-qc", "pr")
    repo.write("src/s.py", ["changed"])
    (repo.d / "SIGNOFF.toml").write_text(TOML.replace("version = 4\n", 'version = 4\nexclude = ["src/s.py"]\n'))
    repo.commit("edit and exclude")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 1 and "src/s.py" in out and "Put the maintenance in its own change" in out, out


def test_the_ignore_revs_file_is_the_projects_and_names_commits(repo):
    repo.write("f.py", ["a"])
    repo.commit("f\n\n" + D0.replace("G0", "G3\nAssisted-by: Claude Opus 6 (Anthropic) [effort=medium]"))
    repo.write("f.py", ["A"])
    fmt = repo.commit("format")
    repo.g("tag", "fmt", fmt)
    owners = lambda: repo.cli("report", "--json")[1]
    before = owners()
    repo.write(".gitignore", [".git-blame-ignore-revs"])
    repo.commit("ignore\n\n" + D0)
    before = owners()
    repo.write(".git-blame-ignore-revs", [fmt])  # ignored by git: not the project's
    assert owners() == before
    (repo.d / ".gitignore").unlink()
    repo.write(".git-blame-ignore-revs", ["fmt"])  # a tag, not a hash
    repo.commit("revs\n\n" + D0)
    code, out = repo.cli("lint")
    assert code == 1 and "is not a commit" in out


def test_a_symlinked_signoff_toml_is_refused(repo, tmp_path):
    outside = tmp_path / "outside.toml"
    outside.write_text(TOML)
    (repo.d / "SIGNOFF.toml").unlink()
    (repo.d / "SIGNOFF.toml").symlink_to(outside)
    code, out = repo.cli("lint")
    assert code == 2 and "symbolic link" in out


def test_a_damaged_cache_is_no_cache(repo, monkeypatch):
    monkeypatch.delenv("AISIGNOFF_NO_CACHE")
    assert repo.cli("lint")[0] == 0
    for f in (repo.d / ".git" / "aisignoff").glob("*.json.gz"):
        data = bytearray(f.read_bytes())
        data[len(data) // 2] ^= 0xFF
        f.write_bytes(bytes(data))
    code, out = repo.cli("lint")
    assert code == 0, out


def test_a_shallow_file_variable_changes_nothing(repo, tmp_path, monkeypatch):
    shallow = tmp_path / "shallow"
    shallow.write_text("")
    monkeypatch.setenv("GIT_SHALLOW_FILE", str(shallow))
    assert repo.cli("lint")[0] == 0


def test_attest_and_correct_check_gits_version(repo, tmp_path, monkeypatch):
    shim = tmp_path / "bin"
    shim.mkdir()
    real = subprocess.run(["which", "git"], capture_output=True, text=True).stdout.strip()
    (shim / "git").write_text(f'#!/bin/sh\nif [ "$1" = "--version" ]; then echo "git version 2.33.0"; exit 0; fi\nexec {real} "$@"\n')
    (shim / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{shim}:{os.environ['PATH']}")
    assert repo.cli("correct", repo.sha, "-H", "H2", "--reviewed-by", "Jane")[0] == 2
    assert repo.cli("attest", "--commit", repo.sha, "-a", "A1", "--findings", "none",
                    "--ai-reviewed-by", "Claude Opus 6 (Anthropic), new session")[0] == 2


def test_a_removed_comment_joins_no_key(repo):
    repo.write("f.py", ["x"])
    repo.commit("f\n\nAI-Genera<!-- hidden -->tion: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n")
    code, out = repo.cli("lint")
    assert code == 1, out


def test_diff_json_and_badges_report_what_lint_reports(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["x"])
    repo.commit("b")
    code, out = repo.cli("diff", "main", "--json", "--declare-from", desc(tmp_path, D0.replace("A0", "A2")))
    # 0.37.0: a description that gives an AI review is an error that says where it goes
    assert any("its line 'AI-Review: A2'" in p for p in json.loads(out)["problems"])
    repo.g("switch", "-q", "main")
    repo.write("c.py", ["x"])
    repo.commit("c\n\n" + D0.replace("A0", "A1\nAI-Reviewed-by: Claude Opus 6 (Anthropic), new session\nAI-Review-Findings: high"))
    repo.cli("badge", "--commits", "--out", str(tmp_path / "b"))
    # 0.37.0: the message's AI review, valid or not, isn't read: the commit's AI review is A0
    assert json.loads((tmp_path / "b" / "ai-review.json").read_text())["message"] == "A0 100%"


def test_the_review_guide_of_a_static_repository_has_no_review_folder_or_gate(tmp_path, monkeypatch):
    from aisignoff.guide import full
    (tmp_path / "SIGNOFF.toml").write_text('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\n'
                                           'Human-Review = "H1"\nReviewed-by = "J"\nAI-Review = "A0"\n')
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "aisignoff-gate.toml").write_text(GATE)
    text = full("review", tmp_path)
    assert "add-only" not in text.split("## This repository", 1)[1].split("##", 1)[0] and "There is no gate" in text
