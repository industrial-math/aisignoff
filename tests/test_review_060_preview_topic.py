"""check-pr refuses GitHub's merge preview given as its own topic (0.60.0): the preview contains the target whether or
not the topic does."""
import json

import pytest

from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal


@pytest.fixture
def r(tmp_path, monkeypatch):
    """A topic, and a target that moved on without it. The preview of both is clean and contains the target."""
    r = proposal(tmp_path, monkeypatch)
    r.desc = tmp_path / "description"
    r.desc.write_text(DECL)
    r.write("f.py", ["two"])
    r.topic = r.commit("edit")
    return r


def advance(r):
    r.g("switch", "-q", "main")
    r.write("target", ["only on main"])
    r.commit("advance\n\n" + DECL)


def check(r, *args, base=None):
    code, out = r.cli("check-pr", "--base", base or r.g("rev-parse", "refs/heads/main"), "--declare-from", str(r.desc),
                      "--author", "Dev", *args)
    result = json.loads(out)
    assert code == result["candidate"]["status"], out
    return (code, result["protection"]["status"]), result["candidate"]["output"], result


def github_preview(r, monkeypatch, number=42):
    r.g("switch", "-q", "--detach", "refs/heads/main")
    r.g("merge", "-q", "--no-ff", "-m", "preview", r.topic)
    sha = r.g("rev-parse", "HEAD")
    for key, value in {"GITHUB_ACTIONS": "true", "GITHUB_REF": f"refs/pull/{number}/merge", "GITHUB_SHA": sha}.items():
        monkeypatch.setenv(key, value)
    return sha


@pytest.mark.parametrize("named", ["hash", "HEAD"])
@pytest.mark.parametrize("also_preview", [False, True])
def test_the_github_preview_is_not_its_own_topic(r, monkeypatch, named, also_preview):
    advance(r)
    sha = github_preview(r, monkeypatch)
    topic = sha if named == "hash" else "HEAD"
    status, out, _ = check(r, "--landing-branch", "main", "--topic", topic,
                           *(("--preview-topic", topic) if also_preview else ()))
    assert status == (2, 2) and "merge preview" in out and "--preview-topic" in out
    status, out, _ = check(r, "--landing-branch", "main", "--topic", r.topic, "--preview-topic", r.topic)
    assert status == (1, 2) and "tree differs" in out  # the real topic lacks the target


def test_a_synced_github_preview_passes_with_its_topic(r, monkeypatch):
    sha = github_preview(r, monkeypatch)
    status, _, result = check(r, "--landing-branch", "main", "--topic", r.topic, "--preview-topic", r.topic)
    assert status == (0, 0) and result["candidate_commit"] == sha


def test_a_topic_checkout_with_a_merge_commit_stays_valid(r, monkeypatch):
    """The job of a merge ref can check out the topic itself: HEAD isn't GITHUB_SHA then."""
    advance(r)
    github_preview(r, monkeypatch)
    r.g("switch", "-q", "topic")
    r.g("merge", "-q", "--no-ff", "-m", "sync", "main")
    assert check(r, "--landing-branch", "main", "--topic", "topic")[0] == (0, 0)


def test_legacy_lint_still_asks_for_the_topic(r, monkeypatch):
    github_preview(r, monkeypatch)
    code, out = r.cli("lint", "--base", "main", "--declare-from", str(r.desc), "--author", "Dev")
    assert code == 1 and "--preview-topic" in out, out
