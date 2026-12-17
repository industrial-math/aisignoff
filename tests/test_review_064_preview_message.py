"""The message of a merge preview says nothing about the topic (0.64.0): the verdict is the same whatever it declares.
The topic's own commits are compared with the description, the merges made on it and what they bring included."""
import json

import pytest

from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401

G0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Dev\n"
G3 = G0.replace("G0", "G3\nAssisted-by: Model (Vendor)")


@pytest.fixture
def r(tmp_path):
    path = tmp_path / "project"
    path.mkdir()
    r = Repo(path, HIST)
    r.write("f.py", ["one"])
    r.commit("baseline\n\n" + DECL)
    r.g("switch", "-qc", "topic")
    r.write("f.py", ["two"])
    r.commit("edit\n\n" + G0)
    return r


def check(r, *args):
    desc = r.d.parent / "description"
    desc.write_text(G0)
    code, out = r.cli("check-pr", "--base", r.g("rev-parse", "main"), "--topic", r.g("rev-parse", "topic"),
                      "--author", "Dev", "--declare-from", str(desc), *args)
    result = json.loads(out)
    result.pop("candidate_commit")
    return code, result


def preview(r, message):
    r.g("switch", "-q", "--detach", "main")
    r.g("merge", "-q", "--no-ff", "topic", "-m", message)
    return check(r, "--preview-topic", r.g("rev-parse", "topic"))


def test_the_message_of_the_preview_changes_nothing(r):
    plain = preview(r, "preview")
    assert plain[0] == 0, plain
    assert preview(r, "preview\n\n" + G3) == plain


@pytest.mark.parametrize("where", ["merge", "merged commit"])
def test_merges_on_the_topic_are_still_compared(r, where):
    r.g("switch", "-qc", "side", "main")
    r.write("g.py", ["side"])
    r.commit("side\n\n" + (G3 if where == "merged commit" else G0))
    r.g("switch", "-q", "topic")
    r.g("merge", "-q", "--no-ff", "side", "-m", "Merge side\n\n" + (G3 if where == "merge" else G0))
    for code, result in (check(r), preview(r, "preview")):
        assert code == 1 and "says G3, above the G0" in result["candidate"]["output"], result
