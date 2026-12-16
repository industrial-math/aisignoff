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
    return publisher.Snapshot("owner/repo", 3, "a" * 40, "b" * 40, "main", "alice", "c" * 64, "github", "trusted", (), "[]")


def envelope(s, c=0, p=0):
    return json.dumps(dict(base=s.base, topic=s.topic, candidate_commit=s.topic, landing_branch=s.landing_branch,
                           author=s.author, description_sha256=s.description_sha256, git_host=s.git_host,
                           protected_paths=[], inherited_policies=[], candidate=dict(status=c, output=""),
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
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: calls.append((args, kwargs)))
    host = publisher.GhStatusHost(snapshot.repository, lambda: snapshot, lambda generation: True)
    host.post("1", "a" * 40, publisher.CANDIDATE, "pending", "Advisory")
    args, kwargs = calls[0]
    assert args[0][:4] == ["gh", "api", "--method", "POST"]
    assert args[0][4] == "repos/owner/repo/statuses/" + "a" * 40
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
