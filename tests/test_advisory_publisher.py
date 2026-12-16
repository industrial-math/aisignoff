"""Local-only tests for the advisory publisher; no GitHub calls or credentials."""
import importlib.util
import json
from pathlib import Path
import sys

import pytest

spec = importlib.util.spec_from_file_location("advisory_publisher", Path(__file__).parents[1] / "examples/github/advisory_publisher.py")
publisher = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = publisher
spec.loader.exec_module(publisher)


@pytest.fixture
def snapshot():
    return publisher.Snapshot("owner/repo", 3, "a" * 40, "b" * 40, "main", "alice", "c" * 64, "github", "trusted", (), "[]", json.dumps(dict(repository=["github.com", "owner", "repo"], project_root=".", object_format="sha1", base_tree="1"*40, candidate_tree="2"*40, topic_tree="2"*40, target_mode="history", candidate_mode="history", watched_paths=["SIGNOFF.toml"], aisignoff="test", pr_number=3)))


def envelope(s, c=0, p=0):
    return json.dumps(dict(base=s.base, topic=s.topic, candidate_commit=s.topic, landing_branch=s.landing_branch,
                           author=s.author, description_sha256=s.description_sha256, git_host=s.git_host,
                           protected_paths=[], inherited_policies=[], comparison=json.loads(s.comparison_json), candidate=dict(status=c, output="", report={}),
                           protection=dict(status=p, output="", applicable=True, incomplete=False,
                                           changes=["SIGNOFF.toml"] if p == 1 else [],
                                           entries=[dict(path="SIGNOFF.toml", before=None, after=["100644", "a" * 40])] if p == 1 else [])))


class Host:
    def __init__(self, snapshot):
        self.value = snapshot
        self.posts = []
        self.valid = True
        self.fail_at = None
        self.stale_at = None

    def snapshot(self):
        return self.value

    def current_generation(self, generation):
        return self.valid and generation == "1" and len(self.posts) != self.stale_at

    def post(self, generation, sha, context, state, description):
        if len(self.posts) == self.fail_at:
            raise OSError("uncertain write")
        self.posts.append((sha, context, state))


def test_two_independent_results_and_order(snapshot):
    host = Host(snapshot)
    publisher.publish(host, snapshot, "1", lambda _: (envelope(snapshot, 0, 1), 0))
    assert [(p[1], p[2]) for p in host.posts] == [(publisher.CANDIDATE, "pending"), (publisher.PROTECTION, "pending"), (publisher.PROTECTION, "failure"), (publisher.CANDIDATE, "success")]


@pytest.mark.parametrize("bad", ["{}", "{} {}", '{"base": 1, "base": 2}', "null"])
def test_malformed_result_never_posts_success(snapshot, bad):
    host = Host(snapshot)
    with pytest.raises(ValueError):
        publisher.publish(host, snapshot, "1", lambda _: (bad, 0))
    assert all(state == "pending" for _, _, state in host.posts)


def test_changed_body_same_sha_is_stale(snapshot):
    from dataclasses import replace
    host = Host(snapshot)
    def evaluate(_):
        host.value = replace(snapshot, description_sha256="new")
        return envelope(snapshot), 0
    with pytest.raises(ValueError):
        publisher.publish(host, snapshot, "1", evaluate)
    assert len(host.posts) == 2


@pytest.mark.parametrize("fail_at", range(4))
def test_uncertain_publication_never_continues(snapshot, fail_at):
    host = Host(snapshot)
    host.fail_at = fail_at
    with pytest.raises(OSError):
        publisher.publish(host, snapshot, "1", lambda _: (envelope(snapshot), 0))
    assert len(host.posts) == fail_at


def test_new_generation_before_candidate_blocks_success(snapshot):
    host = Host(snapshot)
    host.stale_at = 3
    with pytest.raises(ValueError):
        publisher.publish(host, snapshot, "1", lambda _: (envelope(snapshot), 0))
    assert all(context != publisher.CANDIDATE or state != "success" for _, context, state in host.posts)


def test_bool_status_and_wrong_policy_rejected(snapshot):
    obj = json.loads(envelope(snapshot))
    obj["candidate"]["status"] = True
    with pytest.raises(ValueError):
        publisher._verdicts(json.dumps(obj), 1, snapshot)
    obj["candidate"]["status"] = 0
    obj["inherited_policies"] = [{"changed": True}]
    with pytest.raises(ValueError):
        publisher._verdicts(json.dumps(obj), 0, snapshot)


def test_gh_transport_constructs_fixed_argv_without_writing(monkeypatch, snapshot):
    import subprocess
    calls = []
    def run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args[0], 0, stdout=json.dumps({"state": "pending", "context": publisher.CANDIDATE}).encode())
    monkeypatch.setattr(subprocess, "run", run)
    host = publisher.GhStatusHost(snapshot.repository, lambda: snapshot, lambda generation: True)
    host.post("1", "a" * 40, publisher.CANDIDATE, "pending", "Advisory")
    args, kwargs = calls[0]
    assert args[0][:6] == ["gh", "api", "--hostname", "github.com", "--method", "POST"]
    assert args[0][6] == "repos/owner/repo/statuses/" + "a" * 40
    assert kwargs["check"] is True
    with pytest.raises(ValueError):
        host.post("1", "--bad", publisher.CANDIDATE, "success", "bad")
    assert len(calls) == 1


def test_entry_mismatch_never_publishes_success(snapshot):
    obj = json.loads(envelope(snapshot))
    obj["protection"]["entries"] = [{"path": "SIGNOFF.toml", "before": None, "after": ["100644", "a" * 40]}]
    host = Host(snapshot)
    with pytest.raises(ValueError):
        publisher.publish(host, snapshot, "1", lambda _: (json.dumps(obj), 0))
    assert len(host.posts) == 2


def test_incomplete_cannot_be_waived_into_candidate_success(snapshot):
    obj = json.loads(envelope(snapshot, 0, 1))
    obj["protection"]["incomplete"] = True
    host = Host(snapshot)
    with pytest.raises(ValueError):
        publisher.publish(host, snapshot, "1", lambda _: (json.dumps(obj), 0))
    assert len(host.posts) == 2


def test_real_cli_static_envelope_is_bound_to_independent_git_snapshot(tmp_path, monkeypatch):
    import hashlib
    import os
    import subprocess
    from aisignoff import __version__

    repo = tmp_path / "repo"
    repo.mkdir()
    env = dict(os.environ, GIT_AUTHOR_NAME="Jane", GIT_COMMITTER_NAME="Jane",
               GIT_AUTHOR_EMAIL="j@example.org", GIT_COMMITTER_EMAIL="j@example.org",
               AISIGNOFF_NO_CACHE="1", GIT_HOST="github")
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-qb", "main")
    git("remote", "add", "origin", "https://github.com/owner/repo.git")
    (repo / "SIGNOFF.toml").write_text('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Jane"\nAI-Review = "A0"\n')
    (repo / "file").write_text("before\n")
    git("add", ".")
    git("commit", "-qm", "base")
    base, base_tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    git("switch", "-qc", "topic")
    (repo / "file").write_text("after\n")
    git("add", ".")
    git("commit", "-qm", "change")
    topic, topic_tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    body = b"AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n"
    description = tmp_path / "description"
    description.write_bytes(body)
    comparison = dict(repository=["github.com", "owner", "repo"], project_root=".", object_format="sha1",
                      base_tree=base_tree, candidate_tree=topic_tree, topic_tree=topic_tree,
                      target_mode="static", candidate_mode="static", watched_paths=sorted([
                          "SIGNOFF.toml", ".github/aisignoff-gate.toml", ".git-blame-ignore-revs",
                          ".github/workflows", ".github/actions", ".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"]),
                      aisignoff=__version__, pr_number=1)
    snap = publisher.Snapshot("owner/repo", 1, base, topic, "main", "Jane", hashlib.sha256(body).hexdigest(),
                              "github", "test-deployment", (), "[]", json.dumps(comparison))
    host = Host(snap)
    def evaluate(_):
        result = subprocess.run([sys.executable, "-m", "aisignoff", "check-pr", "--base", base,
                                 "--landing-branch", "main", "--topic", topic, "--author", "Jane", "--pr-number", "1",
                                 "--declare-from", str(description)], cwd=repo, env=env, capture_output=True, text=True)
        return result.stdout, result.returncode
    publisher.publish(host, snap, "1", evaluate)
    assert host.posts[-2][2] == "success" and host.posts[-1][2] == "success"


@pytest.mark.parametrize("field,value", [("project_root", "elsewhere"), ("target_mode", "static"),
                                        ("watched_paths", []), ("aisignoff", "other"),
                                        ("repository", ["github.com", "other", "repo"]),
                                        ("pr_number", 9), ("pr_number", 3.0)])
def test_wrong_comparison_identity_rejected(snapshot, field, value):
    obj = json.loads(envelope(snapshot))
    obj["comparison"][field] = value
    with pytest.raises(ValueError):
        publisher._verdicts(json.dumps(obj), 0, snapshot)


def test_wrong_status_acknowledgement_is_uncertain(monkeypatch, snapshot):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a[0], 0, stdout=b'{"state":"success","context":"wrong"}'))
    host = publisher.GhStatusHost(snapshot.repository, lambda: snapshot, lambda _: True)
    with pytest.raises(ValueError):
        host.post("1", "a" * 40, publisher.CANDIDATE, "success", "Advisory")
