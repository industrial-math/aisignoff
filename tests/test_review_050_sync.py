"""A binding check uses one current target and one committed candidate."""
import json

import pytest

from test_review_041_self_blobs import DECL, branch, check, edit, repo, review  # noqa: F401
from test_review_044_override_min_ai import MIN_AI


def preview(repo, topic):
    repo.g("checkout", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "CI preview", topic)


def binding(repo, *args):
    return repo.cli("lint", "--declare-from", repo.desc, "--base", "main", *args)


def test_same_name_concurrent_merge_requires_sync_and_a_new_review(repo):
    branch(repo)
    review(repo, "a.py")
    repo.g("switch", "-q", "main")
    edit(repo, "a.py", 7, "concurrent edit")
    repo.commit("target moves\n\n" + DECL)
    preview(repo, "pr")
    merged_tree = repo.g("rev-parse", "HEAD^{tree}")
    code, out = binding(repo, "--preview-topic", "pr")
    assert code == 1 and "preview tree differs" in out, out
    repo.g("switch", "-q", "pr")
    code, out = binding(repo)
    assert code == 1 and "target moved" in out, out
    repo.g("merge", "-q", "--no-ff", "-m", "sync", "main")
    assert repo.g("rev-parse", "HEAD^{tree}") == merged_tree
    code, out = binding(repo)
    assert code == 1 and "review it again" in out, out
    review(repo, "a.py", name="fresh")
    preview(repo, "pr")
    code, out = binding(repo, "--preview-topic", "pr")
    assert code == 0, out


def test_a_stack_requires_a_sync_after_the_lower_topic_lands(repo):
    repo.g("switch", "-qc", "lower")
    edit(repo, "a.py", 2, "lower")
    repo.commit("lower")
    repo.g("switch", "-qc", "upper")
    repo.write("upper", ["upper"])
    repo.commit("upper")
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "land lower", "-m", DECL, "lower")
    preview(repo, "upper")
    assert repo.g("rev-parse", "HEAD^{tree}") == repo.g("rev-parse", "upper^{tree}")
    code, out = binding(repo, "--preview-topic", "upper")
    assert code == 1 and "target moved" in out, out
    repo.g("switch", "-q", "upper")
    repo.g("merge", "-q", "--no-ff", "-m", "sync", "main")
    assert repo.g("rev-parse", "HEAD^2") == repo.g("rev-parse", "main")
    preview(repo, "upper")
    code, out = binding(repo, "--preview-topic", "upper")
    assert code == 0, out


def test_preview_is_checked_against_independently_selected_parents(repo):
    branch(repo)
    preview(repo, "pr")
    assert binding(repo, "--preview-topic", "pr")[0] == 0
    code, out = binding(repo, "--preview-topic", "main")
    assert code == 1 and "parents don't match" in out, out
    stale_base = repo.g("rev-parse", "main")
    stale_preview = repo.g("rev-parse", "HEAD")
    repo.g("switch", "-q", "main")
    repo.write("new", ["new"])
    repo.commit("target moved\n\n" + DECL)
    repo.g("switch", "-q", "--detach", stale_preview)
    code, out = repo.cli("lint", "--declare-from", repo.desc, "--base", stale_base, "--preview-topic", "pr")
    assert code == 1 and "target moved" in out, out
    code, out = binding(repo, "--preview-topic", "pr")
    assert code == 1 and "preview is stale" in out, out


def test_octopus_preview_is_ambiguous(repo):
    branch(repo)
    repo.g("switch", "-qc", "third", "main")
    repo.write("third", ["third"])
    repo.commit("third")
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "octopus preview", "pr", "third")
    code, out = binding(repo, "--preview-topic", "pr")
    assert code == 1 and "exactly two parents" in out, out


@pytest.mark.parametrize("staged", [False, True])
def test_restoring_base_bytes_in_worktree_cannot_bypass_min_ai(repo, staged):
    repo.write(".github/aisignoff-gate.toml", [MIN_AI])
    repo.commit("require A1\n\n" + DECL)
    before = (repo.d / "a.py").read_bytes()
    branch(repo)
    code, out = binding(repo)
    assert code == 1 and "the gate needs at least A1 for a.py" in out, out
    tip_bytes = (repo.d / "a.py").read_bytes()
    (repo.d / "a.py").write_bytes(before)
    if staged:
        repo.g("add", "a.py")
        (repo.d / "a.py").write_bytes(tip_bytes)
    code, out = binding(repo)
    assert code == 1 and "clean checkout" in out, out
    if not staged:
        code, out = repo.cli("lint", "--declare-from", repo.desc)
        assert code == 0, out  # working estimate still uses the working file


def test_dirty_file_can_change_the_working_report_but_cannot_pass_binding_lint(repo):
    branch(repo)
    review(repo, "a.py")
    code, out = binding(repo)
    assert code == 0 and "Pull request AI review: A2" in out, out
    edit(repo, "b.py", 1, "uncommitted")
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    assert code == 0 and json.loads(out)["pull_request"]["AI-Review"] == "A0", out
    code, out = binding(repo)
    assert code == 1 and "clean checkout" in out, out



def test_a_github_preview_needs_the_expected_topic(repo, monkeypatch):
    branch(repo)
    preview(repo, "pr")
    monkeypatch.setenv("GITHUB_REF", "refs/pull/42/merge")
    monkeypatch.setenv("GITHUB_SHA", repo.g("rev-parse", "HEAD"))
    code, out = binding(repo)
    assert code == 1 and "--preview-topic" in out, out
    code, out = binding(repo, "--preview-topic", "pr")
    assert code == 0, out


def test_untracked_ignore_revs_cannot_change_binding_inputs(repo):
    branch(repo)
    repo.write(".git-blame-ignore-revs", ["bad-ref"])
    code, out = binding(repo)
    assert code == 0, out
    code, out = repo.cli("lint", "--declare-from", repo.desc)
    assert code == 1 and "is not a commit" in out, out



def test_a_committed_invalid_utf8_configuration_is_unusable(repo):
    branch(repo)
    config = repo.d / "SIGNOFF.toml"
    config.write_bytes(config.read_bytes() + b"# invalid UTF-8: \xff\n")
    repo.commit("commit unreadable configuration")
    code, out = binding(repo)
    assert code == 2 and "not UTF-8" in out, out
