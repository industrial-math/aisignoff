"""The grammar of messages follows CommonMark (review of the 1.0 contract at 0.35.3, findings 2, 13 and 20): what
GitHub hides (a comment) or shows as code (a fenced or an indented code block) never declares, a fenced block ends a
box's text, a box's text ends only at a line that starts a block of its own, and before the merge a names line next to
ticked level boxes, which isn't read, is an error."""
import pytest

from aisignoff.gate import merge, parse, template
from aisignoff.history import _boxes, _prose_lines, findings_line, parse_message, parse_trailers, unread_names
from aisignoff.pullrequest import responsible_person
from test_gate import CATCH_ALL, RANKING
from test_review_018 import Repo, no_ci  # noqa: F401

# the grammar is probed with the human review (a message declares generation and human review only, 0.37.0): H1 by
# Jane where the hidden H3 by Kim is hidden
D0 = "AI-Generation: G0\n"
H1 = "Human-Review: H1\nReviewed-by: Jane"
A2 = "Human-Review: H3\nReviewed-by: Kim\nAI-Review-Findings: none\n"
SHOWN = ("H1", ("Jane",))
# a box whose text goes on below it: the **Other:** model box, whose text is the model that wrote the change
TEMPLATE = "- [x] **G3** AI-autonomous\n- [x] **Other:**"


def human_review(body):
    pieces, _ = parse_message(body, "jane", "d")
    return pieces[1].level if 1 in pieces else None, pieces[1].names if 1 in pieces else ()


def other_model(body):
    pieces, _ = parse_message(body + "- [x] **H1** I ran the tests\n", "jane", "d")
    return pieces[0].names


# ---------------------------------------------------------------- comments (finding 2, first row; finding 20)
def test_empty_comments_are_complete():
    # f1_hidden_comment.sh: GitHub shows "AI-Review: A0"; <!--> used to run on to the next -->
    for empty in ("<!-->", "<!--->"):
        assert human_review(f"{D0}\n{empty}\n{H1}\n<!-- end -->\n") == SHOWN, empty
        assert _prose_lines(f"a {empty} b") == ["a   b"]
    assert _prose_lines("a <!----> b") == ["a   b"]  # <!-- and --> with nothing between


def test_an_unclosed_comment_hides_the_rest_wherever_it_opens():
    for opener in ("<!-- reviewer's notes", "Notes <!-- reviewer's notes"):
        body = f"{D0}{H1}\n\n{opener}\n{A2}"
        assert human_review(body) == SHOWN, opener
        assert findings_line(body) is None
    # the text before it on its line counts
    assert _prose_lines("AI-Review: A0 <!-- open\nAI-Review: A2\n") == ["AI-Review: A0 "]


def test_a_closing_comment_marker_between_backticks_closes_the_comment():
    # f2_codespan_close.sh: the comment ends at the first -->, so the A0 after it shows and conflicts with the A2
    body = f"{D0}\n<!-- the template's comments end with `-->`\n{H1}\n\n-->\n{A2}"
    pieces = parse_trailers(body, "d")
    assert any("conflicting Human-Review" in p for p in pieces[1].problems)
    assert _prose_lines("<!-- a\nb `-->` c")[-1] == " ` c"  # also on a later line: a comment holds no inline code


def test_inline_code_before_a_comment_opener_keeps_it_text():
    assert _prose_lines("Skip `<!--` here\nAI-Review: A0") == ["Skip `<!--` here", "AI-Review: A0"]
    assert _prose_lines("``a <!-- b`` -->c") == ["``a <!-- b`` -->c"]
    # a comment that starts first takes the backticks in it: they open no inline code
    assert _prose_lines("x <!-- `a --> b`") == ["x   b`"]
    # a run of backticks inside a longer run starts no inline code ("``a`" is no code span)
    assert _prose_lines("``a` <!-- c -->d") == ["``a`  d"]


def test_text_after_a_comment_opens_no_fence_and_is_no_key():
    # a fence after the comment would hide the A2; none opens, so it shows and conflicts with the A0
    for comment in ("<!-- a\nb -->", "<!-- a -->"):
        body = f"{D0}{H1}\n{comment}```\n{A2}```\n"
        assert any("conflicting Human-Review" in p for p in parse_trailers(body, "d")[1].problems), comment
    assert parse_trailers("<!-- x -->Human-Review: H2\n", "d") == {}


# ---------------------------------------------------------------- fences (finding 2, second row)
@pytest.mark.parametrize("indent", ["    ", "\t", "  \t", " ", " "])
def test_a_fence_after_four_columns_or_other_whitespace_is_no_fence(indent):
    # f6_fence_indent.sh: no fence there, so the "closing" ``` opens one and hides the A2 below it
    body = f"{D0}\nExample of the old way:\n{indent}```\n{H1}\n\n```\n{A2}"
    assert human_review(body) == SHOWN


@pytest.mark.parametrize("indent", ["", " ", "  ", "   "])
def test_a_fence_after_at_most_three_spaces_opens(indent):
    body = f"{D0}{H1}\n{indent}~~~~\n{A2}{indent}~~~~\n"
    assert human_review(body) == SHOWN


def test_what_closes_a_fence():
    hidden = f"```\n{A2}"
    assert human_review(f"{D0}{H1}\n{hidden}```\n") == SHOWN
    assert human_review(f"{D0}{H1}\n{hidden}``` \t\n") == SHOWN  # spaces and tabs after it
    assert human_review(f"{D0}{H1}\n{hidden}   ````\n") == SHOWN  # three spaces, more of them
    for line in ("    ```", "\t```", "~~~", "``", "``` x", "``` "):
        # no closing fence: the block runs to the end of the message, and the A2 after it stays hidden
        assert human_review(f"{D0}{H1}\n{hidden}{line}\n{A2}") == SHOWN, line


def test_an_unclosed_fence_hides_the_rest():
    assert human_review(f"{D0}{H1}\n\n```\n{A2}") == SHOWN
    assert findings_line(f"AI-Review: A1\n```\nAI-Review-Findings: none\n") is None


def test_a_backtick_fence_whose_info_string_has_a_backtick_is_inline_code():
    assert human_review(f"```aisignoff diff``` shows the change\n{D0}{H1}\n") == SHOWN


def test_a_lone_carriage_return_breaks_no_line():
    # f6b_lone_cr.sh: "Example:\r```" is one line, which opens no fence; the ``` at the end opens one and hides nothing
    body = f"{D0}{H1}\n\nExample:\r```\n{A2}```\n"
    assert any("conflicting Human-Review" in p for p in parse_trailers(body, "d")[1].problems)


# ---------------------------------------------------------------- indented code (finding 2, third row)
def test_an_indented_template_declares_nothing():
    # f3_indented_code.sh: a commit message that quotes a filled-in template as code
    quote = "\n".join("    " + line for line in (TEMPLATE + " GPT-6 (OpenAI), reviews/x.md\n\n"
                                                   "AI-Review-Findings: none").split("\n"))
    body = f"A filled-in template now looks like this:\n\n{quote}\n"
    assert parse_message(body, "jane", "d") == ({}, None)
    assert findings_line(body) is None


@pytest.mark.parametrize("indent", ["    ", "\t", " \t", "   \t", "      "])
def test_lines_indented_by_four_columns_dont_count(indent):
    assert _boxes(f"{indent}- [x] **G3** x") == []
    assert findings_line(f"{indent}AI-Review-Findings: none") is None
    assert responsible_person(f"{indent}Responsible person: @jane") is None
    assert _prose_lines(f"a\n{indent}b\nc") == ["a", "", "c"]


def test_a_box_indented_by_at_most_three_spaces_counts():
    for indent in ("", " ", "  ", "   "):
        assert _boxes(f"{indent}- [x] **G3** x") == [(True, "**G3** x", "**G3** x")]
    assert responsible_person("   Responsible person: @jane") == "jane"


def test_a_line_of_spaces_and_tabs_is_blank_not_code():
    assert _prose_lines("a\n    \t\nb") == ["a", "    \t", "b"]


def test_the_template_aisignoff_writes_is_read():
    text = template(merge(None, parse(RANKING + CATCH_ALL, "test")[0]))
    ticked = (text.replace("- [ ] **G3**", "- [x] **G3**").replace("- [ ] **Claude Opus 6** (Anthropic) [effort=]",
                                                                    "- [x] **Claude Opus 6** (Anthropic) [effort=high]")
              .replace("- [ ] **H1**", "- [x] **H1**"))
    pieces, both = parse_message(ticked, "jane", "d")
    assert both is None
    assert [pieces[i].level for i in range(2)] == ["G3", "H1"] and 2 not in pieces  # with_owner_ai adds its A0
    assert pieces[0].names == ("Claude Opus 6 (Anthropic) [effort=high]",)
    assert "**A" not in text and "AI-Review-Findings" not in text  # it has no AI review section any more


def test_nested_boxes_are_read():
    body = "- Declaration\n  - [x] **G3** x\n  - [x] **Claude Opus 6** (Anthropic)\n  - [x] **H1** y\n   - [ ] **A0** z\n"
    pieces, _ = parse_message(body, "jane", "d")
    assert [pieces[i].level for i in range(2)] == ["G3", "H1"] and pieces[0].names == ("Claude Opus 6 (Anthropic)",)


# ---------------------------------------------------------------- where a box ends (finding 13, first bullet)
def test_a_fenced_block_ends_a_box():
    # f4_box_continuation.sh (a): the prose after the fence isn't the model
    body = f"{TEMPLATE}\n```\n$ pytest\n```\nAll tests pass.\n"
    assert other_model(body) == ()
    assert other_model(f"{TEMPLATE}\n    $ pytest\nAll tests pass.\n") == ()  # and so does a line of code


@pytest.mark.parametrize("line", ["**GPT-6** (OpenAI), https://example.org/r.md", "#7 GPT-6 (OpenAI)",
                                  "-->GPT-6 (OpenAI)", "*GPT-6* (OpenAI)", "+GPT-6", "1.5 GPT-6", "#hashtag",
                                  "--- GPT-6", "-- GPT-6"])
def test_a_line_that_only_starts_with_a_marker_goes_on_with_the_box(line):
    # f4_box_continuation.sh (b)
    assert other_model(f"{TEMPLATE}\n{line}\n") == (line,)


@pytest.mark.parametrize("line", ["# Notes", "###### Notes", "#", "- GPT-6", "* GPT-6", "+ GPT-6", "+\tGPT-6",
                                  "1. GPT-6", "12) GPT-6", "> GPT-6", ">GPT-6", "---", "***", "___", "* * *",
                                  "   - GPT-6", "Note: GPT-6", "AI-Review-Findings: none", "**AI-Review-Findings:** none"])
def test_a_block_of_its_own_ends_a_box(line):
    assert other_model(f"{TEMPLATE}\n{line}\n") == ()


# ---------------------------------------------------------------- names lines next to ticked boxes (finding 13)
def test_names_lines_next_to_ticked_level_boxes_are_found():
    body = f"{TEMPLATE} GPT-6 (OpenAI)\nReviewed-by: Jane\nAI-Reviewed-by: X\nassisted-by: Y\nReviewed-by: K\n"
    # AI-Reviewed-by is no names key of a message any more: the check before the merge reports it on its own
    assert unread_names(body) == ["Reviewed-by", "Assisted-by"]
    assert unread_names(body + "Human-Review: H1\n") == ["Assisted-by"]  # read with its level
    assert unread_names(f"{TEMPLATE}\nReviewed-by:\n") == []  # left empty: declares nothing
    assert unread_names("- [ ] **G3** x\n- [ ] **H1** y\nReviewed-by: Jane\n") == []  # no ticked box: lines declare
    assert unread_names(f"{TEMPLATE}\n```\nReviewed-by: Jane\n```\n") == []  # not in code
    assert unread_names("- [x] **A2** x\nReviewed-by: Jane\n") == []  # an A box declares nothing


TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
BOXES = "- [x] **G3** AI-autonomous\n- [x] **Claude Opus 6** (Anthropic)\n- [x] **H1** I ran the tests\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("a.py", ["a"])
    r.commit("init\n\n" + D0 + H1 + "\n")
    return r


def test_a_names_line_next_to_ticked_boxes_fails_before_the_merge(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["b"])
    repo.commit("change")
    d = tmp_path / "d.md"
    d.write_text(BOXES)
    code, out = repo.cli("lint", "--declare-from", str(d), "--author", "jane", "--base", "main")
    assert code == 0, out
    d.write_text(BOXES + "Assisted-by: GPT-6 (OpenAI)\n")
    code, out = repo.cli("lint", "--declare-from", str(d), "--author", "jane", "--base", "main")
    assert code == 1 and "its Assisted-by line isn't read next to ticked level boxes" in out, out


def test_a_names_line_next_to_ticked_boxes_stays_ignored_in_history(repo):
    repo.write("b.py", ["b"])
    repo.commit("Feature (#2)\n\n" + BOXES + "AI-Reviewed-by: GPT-6 (OpenAI)\n")
    code, out = repo.cli("lint")
    assert code == 0, out


# ---------------------------------------------------------------- A boxes (0.37.0)
@pytest.mark.parametrize("text", ["**A2** Model and report: GPT-6 (OpenAI), r.md", "**A1** Model: GPT-6", "**A0** none"])
def test_an_a_box_declares_nothing(text):
    pieces, _ = parse_message(f"- [x] **G0** x\n- [x] **H1** y\n- [x] {text}\n", "jane", "d")
    assert sorted(pieces) == [0, 1]
    assert parse_message(f"- [x] {text}\n", "jane", "d") == ({}, None)
