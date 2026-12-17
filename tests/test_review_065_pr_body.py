"""pr-body prints no description that the check before the merge reads otherwise: one that mixes G boxes with filled
generation key lines, or hides the responsible person in an example (0.65.0)."""
import pytest

from aisignoff import prbody
from aisignoff.history import parse_message
from aisignoff.pullrequest import responsible_person
from pr_check import check_pr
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


COMMENT = "<!-- Name the responsible person below. -->"
FILLED = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Dev\n"


@pytest.mark.parametrize("example", [f"```md\n{COMMENT}\n```", f"~~~\n{COMMENT}\nResponsible person: @x\n~~~",
                                     f"<!--\n```\n-->\n```\n{COMMENT}\n```"])
def test_the_responsible_person_stands_outside_an_example(tmp_path, monkeypatch, example):
    r = project(tmp_path, monkeypatch)
    template = f"{example}\n\n{FILLED}".replace("Dev", "alice")
    code, out, err = body(r, template, "--responsible", "alice")
    assert code == 0 and out == template + "\nResponsible person: @alice\n", out + err
    description = tmp_path / "body"
    description.write_text(out)
    r.g("checkout", "-q", "--", ".")
    code, shown = check_pr(r, description, author="example[bot]")
    assert code == 0, shown
    # the placeholder of --bot is as visible, for the caller to fill in
    out = body(r, template, "--bot")[1]
    assert out == template + "\nResponsible person: @<human login>\n"
    assert responsible_person(out.replace("<human login>", "alice")) == "alice"


def test_the_comment_in_the_text_comes_before_the_end():
    text = f"```\n{COMMENT}\n```\n\n{COMMENT}\n\n## More\n"
    assert prbody.with_responsible(text, "alice") == \
        f"```\n{COMMENT}\n```\n\n{COMMENT}\n\nResponsible person: @alice\n\n## More\n"


@pytest.mark.parametrize("end", ["```md\nexample", f"```md\n{COMMENT}", "<!-- never closed"])
@pytest.mark.parametrize("option", [("--responsible", "alice"), ("--bot",)])
def test_a_template_that_hides_its_end_stops_it(tmp_path, monkeypatch, end, option):
    r = project(tmp_path, monkeypatch)
    code, out, err = body(r, FILLED + "\n" + end, *option)
    assert code == 2 and out == "" and "never closed" in err, out + err
    # a visible line stays, and nothing is added
    template = f"Responsible person: @bob\n{FILLED}\n{end}\n"
    assert body(r, template.rstrip("\n"), *option)[:2] == (0, template)
