"""pr-body prints no description that the check before the merge reads otherwise: one that mixes G boxes with filled
generation key lines (0.65.0)."""
import pytest

from aisignoff.history import parse_message
from test_review_018 import no_ci  # noqa: F401
from test_review_063_pr_body import body, project

BOXES = "- [ ] **G3**\n- [ ] **Low**\n- [ ] **H1**\n\n"


@pytest.mark.parametrize("lines,named", [
    ("AI-Generation: G3\nAssisted-by: High\nHuman-Review: H1\nReviewed-by: Dev", "AI-Generation: and Assisted-by:"),
    ("AI-Generation: G3\nAssisted-by:", "AI-Generation:"), ("AI-Generation:\nassisted-by: High", "Assisted-by:")])
def test_g_boxes_next_to_filled_generation_lines_stop_it(tmp_path, monkeypatch, lines, named):
    """The check read High from the key lines, after pr-body had ticked Low."""
    r = project(tmp_path, monkeypatch)
    code, out, err = body(r, BOXES + lines, "--model", "Low", "--effort", "high")
    assert code == 2 and out == "" and f"fills in {named} as well" in err, out + err
    # without --model, the template is printed as it is
    assert body(r, BOXES + lines)[:2] == (0, BOXES + lines + "\n")


@pytest.mark.parametrize("template", [
    BOXES + "AI-Generation:\nAssisted-by: <!-- the model -->",  # blank lines
    BOXES + "```\nAI-Generation: G3\nAssisted-by: High\n```",  # an example
    BOXES + "Human-Review: H1\nReviewed-by: Dev",  # another axis
    "AI-Generation: G3\nAssisted-by:\nHuman-Review: H1\nReviewed-by: Dev",  # key lines only
    "AI-Generation: G3\nAssisted-by: High\n\n- [ ] **H1**"])
def test_one_form_of_the_generation_is_filled_in(tmp_path, monkeypatch, template):
    r = project(tmp_path, monkeypatch)
    code, out, err = body(r, template, "--model", "Low", "--effort", "high")
    assert code == 0, err
    names = parse_message(out.replace("[ ] **G3**", "[x] **G3**"), "Dev", "it")[0][0].names
    assert names == ("Low [effort=high]",)
