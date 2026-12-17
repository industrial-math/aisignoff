"""The four fields of an AI review are refused in a description in the form of a filled-in template too (0.64.0): in a
list, or with the key in bold. In a review-only pull request such a claim passed, and no record holds it."""
import pytest

from pr_check import check_pr
from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal

FIELDS = {"AI-Review": "A2", "AI-Reviewed-by": "Nova", "AI-Review-Report": "reviews/report.md",
          "AI-Review-Findings": "critical"}
FORMS = ["- **{}:** {}", "- {}: {}", "**{}:** {}", "* __{}__: **{}**", "  + *{}:* `{}`"]


@pytest.fixture(params=["review only", "with code"])
def r(tmp_path, monkeypatch, request):
    r = proposal(tmp_path, monkeypatch)
    r.write("reviews/report.md", ["notes"])
    if request.param == "with code":
        r.write("f.py", ["two"])
    r.commit("report")
    r.declared = DECL if request.param == "with code" else ""
    return r


def checked(r, body):
    description = r.d.parent / "body"
    description.write_text(r.declared + "\n" + body)
    return check_pr(r, description)


@pytest.mark.parametrize("form", FORMS)
def test_each_field_is_refused(r, form):
    code, out = checked(r, "\n".join(form.format(key, value) for key, value in FIELDS.items()))
    assert code == 1, out
    for line in ("its line 'AI-Review: A2'", "its AI-Reviewed-by line", "its AI-Review-Report line",
                 "its AI-Review-Findings line"):
        assert line in out, out


@pytest.mark.parametrize("key", FIELDS)
def test_one_field_is_enough(r, key):
    assert checked(r, f"- **{key}:** {FIELDS[key]}")[0] == 1


@pytest.mark.parametrize("body", ["- **AI-Review:** A0", "**AI-Review:** **A0**", "\n".join(f"- **{key}:**" for key in FIELDS),
                                  "```\n- **AI-Review:** A2\n```", "<!-- - **AI-Review:** A2 -->", "    - AI-Review: A2",
                                  "The line `AI-Review: A2` goes into a record.", "- See AI-Review: A2"])
def test_the_others_stay_legal(r, body):
    code, out = checked(r, body)
    assert code == 0, out
