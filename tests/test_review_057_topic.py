"""check-pr judges the topic the caller names (0.57.0): --topic is required, and a checkout of anything else is either
a verified merge preview (--preview-topic) or refused. HEAD never stands in for the topic."""
import json

import pytest

from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal


def check(r, *args):
    desc = r.d.parent / "description"
    desc.write_text(DECL)
    code, out = r.cli("check-pr", "--base", r.base, "--landing-branch", "main", "--declare-from", str(desc),
                      "--author", "Dev", *args)
    result = json.loads(out)
    assert code == result["candidate"]["status"], out
    return (code, result["protection"]["status"]), result["candidate"]["output"], result


@pytest.fixture
def r(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.base = r.g("rev-parse", "main")
    r.write("f.py", ["two"])
    r.topic = r.commit("edit")
    return r


def preview(r, tree="topic", parents=("main", "topic")):
    """A two-parent commit at HEAD, detached, with the tree of another revision."""
    sha = r.g("commit-tree", r.g("rev-parse", f"{tree}^{{tree}}"), *(x for p in parents for x in ("-p", p)),
              "-m", "preview")
    r.g("switch", "-q", "--detach", sha)
    return sha


def other_tree(r):
    r.g("switch", "-q", "-c", "other", "main")
    r.write("f.py", ["something else"])
    r.commit("another edit")


def test_without_a_topic_nothing_is_judged(r):
    status, out, _ = check(r)
    assert status == (2, 2) and "needs --topic" in out
    preview(r)
    status, out, _ = check(r, "--preview-topic", r.topic)
    assert status == (2, 2) and "needs --topic" in out


@pytest.mark.parametrize("env", [{}, {"GITLAB_CI": "true", "CI_MERGE_REQUEST_EVENT_TYPE": "merged_result"},
                                 {"GITHUB_REF": "refs/pull/1/merge"}], ids=["local", "gitlab", "github"])
def test_a_preview_of_another_tree_is_refused_on_every_host(r, monkeypatch, env):
    other_tree(r)
    sha = preview(r, tree="other")
    for key, value in {**env, "GITHUB_SHA": sha}.items():
        monkeypatch.setenv(key, value)
    assert check(r)[0] == (2, 2)
    status, out, _ = check(r, "--topic", r.topic)
    assert status == (2, 2) and "--preview-topic" in out
    status, out, _ = check(r, "--topic", r.topic, "--preview-topic", r.topic)
    assert status == (1, 2) and "tree differs" in out


def test_a_verified_preview_passes_and_names_the_topic(r):
    sha = preview(r)
    status, _, result = check(r, "--topic", r.topic, "--preview-topic", r.topic)
    assert status == (0, 0)
    assert (result["topic"], result["candidate_commit"]) == (r.topic, sha)


def test_a_preview_with_other_parents_is_refused(r):
    preview(r, parents=("topic", "main"))
    status, out, _ = check(r, "--topic", r.topic, "--preview-topic", r.topic)
    assert status == (1, 2) and "parents don't match" in out


def test_the_two_topics_must_be_one_commit(r):
    other_tree(r)
    preview(r)
    status, out, _ = check(r, "--topic", r.topic, "--preview-topic", "other")
    assert status == (2, 2) and "is not the commit of --topic" in out


def test_another_checkout_is_not_the_topic(r):
    other_tree(r)
    status, out, _ = check(r, "--topic", "topic")
    assert status == (2, 2) and "HEAD is not the commit of --topic" in out
    status, out, _ = check(r, "--topic", "missing")
    assert status == (2, 2) and "--topic missing" in out


def test_a_topic_that_merged_the_target_needs_no_preview(r):
    r.g("switch", "-q", "main")
    r.write("g", ["advance"])
    r.base = r.commit("advance\n\n" + DECL)
    r.g("switch", "-q", "topic")
    r.g("merge", "-q", "--no-ff", "-m", "sync", "main")
    assert check(r, "--topic", "topic")[0] == (0, 0)
