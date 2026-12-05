"""The findings of the release-readiness review of 0.28.5 (reviews/2026-12-02-v0.28.5-contract.md): a project folder
whose name starts with a space sharing a cache key, an exact binary rename in a subproject, the personal ignore file,
an AI review box without "Model:", a numbered item after a box, the commit badges and TODO names or an invalid
generation, an unreadable file, a review folder spelt with "./", badge --commits and a missing default branch,
attest --commit of a merged side commit, and two models for the box Other."""
import json
import os
import subprocess
import sys

import pytest

from aisignoff import prbody

CONFIG = 'version = 4\n[history]\ndefault-branch = "main"\n'
G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Sam\nAI-Review: A0"
G3 = G0.replace("G0", "G3\nAssisted-by: Tool")


@pytest.fixture
def env(tmp_path, monkeypatch):
    for k in ("GITHUB_EVENT_NAME", "GITHUB_ACTIONS", "GITHUB_REF", "GITHUB_EVENT_PATH", "AISIGNOFF_NO_CACHE"):
        monkeypatch.delenv(k, raising=False)
    e = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", XDG_CONFIG_HOME=str(tmp_path / "xdg"),
             XDG_CACHE_HOME=str(tmp_path / "cache"))
    return e


def run(where, env, *cmd, check=True, **extra):
    return subprocess.run(cmd, cwd=where, env={**env, **extra}, capture_output=True, text=True, check=check)


def cli(where, env, *args, **extra):
    return run(where, env, sys.executable, "-m", "aisignoff", *args, check=False, **extra)


def repo(path, env):
    path.mkdir()
    run(path, env, "git", "init", "-qb", "main")
    run(path, env, "git", "config", "user.email", "sam@example.org")
    run(path, env, "git", "config", "user.name", "Sam")
    return path


def commit(p, env, body):
    run(p, env, "git", "add", "-A")
    run(p, env, "git", "commit", "-qm", "change\n\n" + body)


def files(p, env, **extra):
    r = cli(p, env, "report", "--json", **extra)
    return {f["path"]: f for f in json.loads(r.stdout)["files"]}


# ---------------------------------------------------------------- 1. the cache key and a folder name with a space
def test_a_project_folder_starting_with_a_space_has_its_own_cache_key(tmp_path, env):
    p = repo(tmp_path / "prefix", env)
    for folder in (p / "pkg", p / " pkg"):
        folder.mkdir()
        (folder / "SIGNOFF.toml").write_text(CONFIG)
    (p / "pkg" / "code").write_text("one\n")
    commit(p, env, G0)
    (p / " pkg" / "code").write_text("two\n")
    commit(p, env, G3)
    assert files(p / "pkg", env)["code"]["AI-Generation"] == "G0"  # fills the cache first
    assert files(p / " pkg", env)["code"]["AI-Generation"] == "G3"


# ---------------------------------------------------------------- 2. an exact binary rename in a subproject
def test_an_exact_binary_rename_in_a_subproject_keeps_its_owner(tmp_path, env):
    p = repo(tmp_path / "mono", env)
    (p / "pkg").mkdir()
    (p / "pkg" / "SIGNOFF.toml").write_text(CONFIG)
    (p / "pkg" / "old").write_bytes(b"\0xyz")
    commit(p, env, G3)
    run(p / "pkg", env, "git", "mv", "old", "new")
    commit(p, env, G0)
    assert files(p / "pkg", env)["new"]["AI-Generation"] == "G3"


# ---------------------------------------------------------------- 3. the personal ignore file
def test_the_personal_ignore_file_doesnt_change_the_files_checked(tmp_path, env):
    p = repo(tmp_path / "users", env)
    (p / "SIGNOFF.toml").write_text('version = 4\n[[annotations]]\npath = "core"\nAI-Generation = "G0"\n'
                                    'Human-Review = "H1"\nReviewed-by = "Sam"\nAI-Review = "A0"\n')  # static: all three
    (p / "core").write_text("one\n")
    commit(p, env, G0)
    (p / "draft.py").write_text("three\n")
    personal = tmp_path / "personal"
    (personal / "git").mkdir(parents=True)
    (personal / "git" / "ignore").write_text("draft.py\n")
    plain = cli(p, env, "lint")
    with_ignore = cli(p, env, "lint", XDG_CONFIG_HOME=str(personal))
    assert plain.returncode == with_ignore.returncode == 1


# ---------------------------------------------------------------- 4. the boxes of a landed message
TEMPLATE = """Title

- [x] **G0** Written by a human
- [x] **H1** I ran the tests
- [x] **A2** {a2}
{after}
AI-Review-Findings: none
"""


def landed(tmp_path, env, a2, after=""):
    p = repo(tmp_path / "boxes", env)
    (p / "SIGNOFF.toml").write_text(CONFIG)
    (p / "code").write_text("one\n")
    commit(p, env, TEMPLATE.format(a2=a2, after=after))
    return p


def test_an_ai_review_box_without_model_names_no_reviewer(tmp_path, env):
    p = landed(tmp_path, env, "Model review completed")
    f = files(p, env)["code"]
    assert f.get("AI-Reviewed-by") in (None, [], ()) and cli(p, env, "lint").returncode == 1


def test_a_numbered_item_below_a_box_isnt_part_of_its_model(tmp_path, env):
    p = landed(tmp_path, env, "A different model checked it. Model: Example", "1. Sign checklist\n")
    assert files(p, env)["code"]["AI-Reviewed-by"] == ["Example"]


# ---------------------------------------------------------------- 5. the commit badges
def badges(p, env, tmp_path):
    out = tmp_path / "badges"
    r = cli(p, env, "badge", "--commits", "--out", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    return {f.name: json.loads(f.read_text())["message"] for f in out.glob("*.json")}


def test_a_commit_whose_names_are_todo_counts_as_unknown(tmp_path, env):
    p = repo(tmp_path / "todo", env)
    (p / "SIGNOFF.toml").write_text(CONFIG)
    (p / "code").write_text("one\n")
    commit(p, env, G3.replace("Tool", "TODO").replace("Sam", "TODO"))
    got = badges(p, env, tmp_path)
    assert "G3" not in got["ai-generation.json"] and "H1" not in got["ai-human-review.json"]


def test_an_invalid_generation_keeps_the_other_axes_counted(tmp_path, env):
    p = repo(tmp_path / "invalid", env)
    (p / "code").write_text("one\n")
    commit(p, env, G3.replace("G3", "g3"))
    got = badges(p, env, tmp_path)
    assert got["ai-human-review.json"] == "H1 100%" and "unknown" in got["ai-generation.json"]


def test_badge_commits_refuses_a_default_branch_that_isnt_there(tmp_path, env):
    p = repo(tmp_path / "branch", env)
    (p / "SIGNOFF.toml").write_text(CONFIG.replace('"main"', '"trunk"'))
    commit(p, env, G0)
    assert cli(p, env, "badge", "--commits", "--out", str(tmp_path / "b")).returncode == 2


# ---------------------------------------------------------------- 6. an unreadable file
@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every file")
def test_an_unreadable_file_is_an_error_not_zero_lines(tmp_path, env):
    p = repo(tmp_path / "unreadable", env)
    (p / "SIGNOFF.toml").write_text('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\n'
                                    'Human-Review = "H1"\nReviewed-by = "Sam"\nAI-Review = "A0"\n')  # static: all three
    (p / "core").write_text("one\ntwo\n")
    commit(p, env, G0)
    (p / "core").chmod(0)
    try:
        r = cli(p, env, "report", "--tree", "--json")
        assert r.returncode == 2 and "core can't be read" in r.stderr + r.stdout
    finally:
        (p / "core").chmod(0o644)


# ---------------------------------------------------------------- 7. the review folder's spelling
def test_a_review_folder_spelt_with_a_dot_is_the_folder(tmp_path, env):
    p = repo(tmp_path / "dot", env)
    (p / "SIGNOFF.toml").write_text('version = 4\n[review]\ndir = "docs/./reviews"\n[[annotations]]\npath = "**"\n'
                                    'AI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Sam"\nAI-Review = "A0"\n')
    (p / "docs" / "reviews").mkdir(parents=True)
    (p / "docs" / "reviews" / "report.md").write_text("review\n")
    commit(p, env, G0)
    assert "docs/reviews/report.md" not in files(p, env)


# ---------------------------------------------------------------- 8. attest --commit of a merged side commit
def test_attest_refuses_a_commit_inside_a_merged_branch(tmp_path, env):
    p = repo(tmp_path / "side", env)
    (p / "SIGNOFF.toml").write_text(CONFIG)
    (p / "a").write_text("a\n")
    commit(p, env, G0)
    run(p, env, "git", "switch", "-qc", "topic")
    (p / "b").write_text("b\n")
    commit(p, env, G0)
    run(p, env, "git", "switch", "-q", "main")
    run(p, env, "git", "merge", "-q", "--no-ff", "-m", "Merge\n\n" + G0, "topic")
    r = cli(p, env, "attest", "--commit", "HEAD^2", "-H", "H3", "--reviewed-by", "Sam")
    assert r.returncode == 2 and "first-parent history" in r.stderr
    assert "attestations" not in (p / "SIGNOFF.toml").read_text()


# ---------------------------------------------------------------- 9. two models for the box Other
def test_two_models_without_a_box_both_go_into_the_box_other():
    template = "- [ ] **G3** x\n- [ ] **Claude Opus 6** (Anthropic) [effort=]\n- [ ] **Other:** \n- [ ] **H1** x\n"
    out, _ = prbody.with_models(template, ["Writer 1 (Lab)", "Writer 2 (Lab)"], "high")
    line = next(x for x in out.splitlines() if "**Other:**" in x)
    assert line.startswith("- [x]") and "Writer 1 (Lab) [effort=high], Writer 2 (Lab) [effort=high]" in line
