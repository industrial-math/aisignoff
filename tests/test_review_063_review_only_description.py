"""The description of a pull request that only adds reviews needs no declaration, and what it gives of an AI review is
refused as in any other description (0.63.0): only a record file holds one, so it would be lost."""
import pytest

from pr_check import check_pr
from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal

REVIEW = "AI-Review: A3\nAI-Reviewed-by: Nova\nAI-Review-Report: reviews/report.md\nAI-Review-Findings: critical\n"


def checked(tmp_path, r, body, **given):
    description = tmp_path / "body"
    description.write_text(body)
    return check_pr(r, description, **given)


@pytest.fixture
def review(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("reviews/report.md", ["critical: f.py is wrong"])
    r.commit("report")
    return r


def test_a_review_in_the_description_is_refused(tmp_path, review):
    code, out = checked(tmp_path, review, REVIEW)
    assert code == 1 and "aisignoff attest" in out, out
    for key in ("AI-Review: A3", "AI-Reviewed-by", "AI-Review-Report", "AI-Review-Findings"):
        assert f"the pull request description: its {'line ' if ':' in key else ''}" in out and key in out, out


@pytest.mark.parametrize("body", [*REVIEW.splitlines(), "- [x] **A2** a review", "- **AI-Review-Findings:** major"])
def test_each_part_of_one_is(tmp_path, review, body):
    code, out = checked(tmp_path, review, body)
    assert code == 1 and "an AI review is recorded in a record file" in out, out


@pytest.mark.parametrize("body", ["", "A review of f.py.", "AI-Review: A0", "AI-Review:\nAI-Reviewed-by:\nAI-Review-Findings:",
                                  "- [x] **A0** none\n- [ ] **A2** a review", "```\n" + REVIEW + "```", DECL, "AI-Generation: G3"])
def test_the_others_stay_legal(tmp_path, review, body):
    code, out = checked(tmp_path, review, body)
    assert code == 0, out


def test_it_holds_where_the_change_only_deletes_dead_records(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write("reviews/broken.toml", ["[broken"])
    r.commit("broken")
    r.g("switch", "-q", "topic")
    r.g("merge", "-q", "--ff-only", "main")
    r.g("rm", "-q", "reviews/broken.toml")
    r.commit("delete it")
    assert checked(tmp_path, r, "")[0] == 0
    assert checked(tmp_path, r, REVIEW)[0] == 1
