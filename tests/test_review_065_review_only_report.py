"""The report of check-pr gives A0 as the AI review of a change without one, also where the description declares nothing
(contract 6.3, 0.65.0)."""
import pytest

from pr_check import pr_report, proposal_result
from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import STATIC, proposal


@pytest.mark.parametrize("body", ["", "A review of f.py.", DECL])
@pytest.mark.parametrize("path", ["reviews/report.md", "f.py"], ids=["review only", "edit"])
def test_the_ai_review_is_a0(tmp_path, monkeypatch, path, body):
    r = proposal(tmp_path, monkeypatch, HIST)
    r.write(path, ["text"])
    r.commit("change")
    description = tmp_path / "body"
    description.write_text(body)
    result = proposal_result(r, description)["candidate"]
    assert result["status"] == (1 if path == "f.py" and body != DECL else 0), result["output"]
    given = result["report"]["pull_request"]
    assert given["AI-Review"] == "A0" and given["AI-Reviewed-by"] == [] and given["AI-Review-Findings"] is None
    # it declares nothing else
    assert (given["AI-Generation"] is None) == (body != DECL)


def test_static_mode_declares_no_ai_review_for_it(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, STATIC)
    r.write("f.py", ["text"])
    r.commit("change")
    (tmp_path / "body").write_text("")
    assert pr_report(r, tmp_path / "body")["pull_request"]["AI-Review"] is None
