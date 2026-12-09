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

D0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\n"
A2 = "AI-Review: A2\nAI-Reviewed-by: GPT-6 (OpenAI), https://example.org/review.md\nAI-Review-Findings: none\n"
TEMPLATE = ("- [x] **G3** AI-autonomous\n- [x] **Claude Opus 6** (Anthropic)\n- [x] **H1** I ran the tests\n"
            "- [x] **A2** A different model checked it. Model and report:")


def ai_review(body):
    pieces, _ = parse_message(body, "jane", "d")
    return pieces[2].level if 2 in pieces else None, pieces[2].names if 2 in pieces else ()


# ---------------------------------------------------------------- comments (finding 2, first row; finding 20)
def test_empty_comments_are_complete():
    # f1_hidden_comment.sh: GitHub shows "AI-Review: A0"; <!--> used to run on to the next -->
    for empty in ("<!-->", "<!--->"):
        assert ai_review(f"{D0}\n{empty}\nAI-Review: A0\n<!-- end -->\n") == ("A0", ()), empty
        assert _prose_lines(f"a {empty} b") == ["a   b"]
    assert _prose_lines("a <!----> b") == ["a   b"]  # <!-- and --> with nothing between


def test_an_unclosed_comment_hides_the_rest_wherever_it_opens():
    for opener in ("<!-- reviewer's notes", "Notes <!-- reviewer's notes"):
        body = f"{D0}AI-Review: A0\n\n{opener}\n{A2}"
        assert ai_review(body) == ("A0", ()), opener
        assert findings_line(body) is None
    # the text before it on its line counts
    assert _prose_lines("AI-Review: A0 <!-- open\nAI-Review: A2\n") == ["AI-Review: A0 "]


def test_a_closing_comment_marker_between_backticks_closes_the_comment():
    # f2_codespan_close.sh: the comment ends at the first -->, so the A0 after it shows and conflicts with the A2
    body = f"{D0}\n<!-- the template's comments end with `-->`\nAI-Review: A0\n\n-->\n{A2}"
    pieces = parse_trailers(body, "d")
    assert any("conflicting AI-Review" in p for p in pieces[2].problems)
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
        body = f"{D0}AI-Review: A0\n{comment}```\n{A2}```\n"
        assert any("conflicting AI-Review" in p for p in parse_trailers(body, "d")[2].problems), comment
    assert parse_trailers("<!-- x -->AI-Review: A2\n", "d") == {}


# ---------------------------------------------------------------- fences (finding 2, second row)
@pytest.mark.parametrize("indent", ["    ", "\t", "  \t", " ", " "])
def test_a_fence_after_four_columns_or_other_whitespace_is_no_fence(indent):
    # f6_fence_indent.sh: no fence there, so the "closing" ``` opens one and hides the A2 below it
    body = f"{D0}\nExample of the old way:\n{indent}```\nAI-Review: A0\n\n```\n{A2}"
    assert ai_review(body) == ("A0", ())


@pytest.mark.parametrize("indent", ["", " ", "  ", "   "])
def test_a_fence_after_at_most_three_spaces_opens(indent):
    body = f"{D0}AI-Review: A0\n{indent}~~~~\n{A2}{indent}~~~~\n"
    assert ai_review(body) == ("A0", ())


def test_what_closes_a_fence():
    hidden = f"```\n{A2}"
    assert ai_review(f"{D0}AI-Review: A0\n{hidden}```\n") == ("A0", ())
    assert ai_review(f"{D0}AI-Review: A0\n{hidden}``` \t\n") == ("A0", ())  # spaces and tabs after it
    assert ai_review(f"{D0}AI-Review: A0\n{hidden}   ````\n") == ("A0", ())  # three spaces, more of them
    for line in ("    ```", "\t```", "~~~", "``", "``` x", "``` "):
        # no closing fence: the block runs to the end of the message, and the A2 after it stays hidden
        assert ai_review(f"{D0}AI-Review: A0\n{hidden}{line}\n{A2}") == ("A0", ()), line


def test_an_unclosed_fence_hides_the_rest():
    assert ai_review(f"{D0}AI-Review: A0\n\n```\n{A2}") == ("A0", ())
    assert findings_line(f"AI-Review: A1\n```\nAI-Review-Findings: none\n") is None


def test_a_backtick_fence_whose_info_string_has_a_backtick_is_inline_code():
    assert ai_review(f"```aisignoff diff``` shows the change\n{D0}AI-Review: A0\n") == ("A0", ())


def test_a_lone_carriage_return_breaks_no_line():
    # f6b_lone_cr.sh: "Example:\r```" is one line, which opens no fence; the ``` at the end opens one and hides nothing
    body = f"{D0}AI-Review: A0\n\nExample:\r```\n{A2}```\n"
    assert any("conflicting AI-Review" in p for p in parse_trailers(body, "d")[2].problems)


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
              .replace("- [ ] **H1**", "- [x] **H1**").replace("- [ ] **A1**", "- [x] **A1**")
              .replace("AI-Review-Findings: ", "AI-Review-Findings: none"))
    pieces, both = parse_message(ticked, "jane", "d")
    assert both is None
    assert [pieces[i].level for i in range(3)] == ["G3", "H1", "A1"]
    assert pieces[0].names == ("Claude Opus 6 (Anthropic) [effort=high]",)
    assert findings_line(ticked) == "none"


def test_nested_boxes_are_read():
    body = "- Declaration\n  - [x] **G3** x\n  - [x] **Claude Opus 6** (Anthropic)\n  - [x] **H1** y\n   - [ ] **A0** z\n"
    pieces, _ = parse_message(body, "jane", "d")
    assert [pieces[i].level for i in range(3)] == ["G3", "H1", "A0"]


# ---------------------------------------------------------------- where a box ends (finding 13, first bullet)
def test_a_fenced_block_ends_a_box():
    # f4_box_continuation.sh (a): the prose after the fence isn't the reviewer
    body = f"{TEMPLATE}\n```\n$ pytest\n```\nAll tests pass.\n"
    assert ai_review(body) == ("A2", ())
    assert ai_review(f"{TEMPLATE}\n    $ pytest\nAll tests pass.\n") == ("A2", ())  # and so does a line of code


@pytest.mark.parametrize("line", ["**GPT-6** (OpenAI), https://example.org/r.md", "#7 GPT-6 (OpenAI)",
                                  "-->GPT-6 (OpenAI)", "*GPT-6* (OpenAI)", "+GPT-6", "1.5 GPT-6", "#hashtag",
                                  "--- GPT-6", "-- GPT-6"])
def test_a_line_that_only_starts_with_a_marker_goes_on_with_the_box(line):
    # f4_box_continuation.sh (b)
    assert ai_review(f"{TEMPLATE}\n{line}\n") == ("A2", (line,))


@pytest.mark.parametrize("line", ["# Notes", "###### Notes", "#", "- GPT-6", "* GPT-6", "+ GPT-6", "+\tGPT-6",
                                  "1. GPT-6", "12) GPT-6", "> GPT-6", ">GPT-6", "---", "***", "___", "* * *",
                                  "   - GPT-6", "Note: GPT-6", "AI-Review-Findings: none", "**AI-Review-Findings:** none"])
def test_a_block_of_its_own_ends_a_box(line):
    assert ai_review(f"{TEMPLATE}\n{line}\n") == ("A2", ())


# ---------------------------------------------------------------- names lines next to ticked boxes (finding 13)
def test_names_lines_next_to_ticked_level_boxes_are_found():
    body = f"{TEMPLATE} GPT-6 (OpenAI), r.md\nReviewed-by: Jane\nAI-Reviewed-by: X\nassisted-by: Y\nReviewed-by: K\n"
    assert unread_names(body) == ["Reviewed-by", "AI-Reviewed-by", "Assisted-by"]
    assert unread_names(body + "Human-Review: H1\n") == ["AI-Reviewed-by", "Assisted-by"]  # read with its level
    assert unread_names(f"{TEMPLATE}\nAI-Reviewed-by:\n") == []  # left empty: declares nothing
    assert unread_names("- [ ] **G3** x\n- [ ] **H1** y\nReviewed-by: Jane\n") == []  # no ticked box: lines declare
    assert unread_names(f"{TEMPLATE}\n```\nReviewed-by: Jane\n```\n") == []  # not in code


TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
BOXES = ("- [x] **G3** AI-autonomous\n- [x] **Claude Opus 6** (Anthropic)\n- [x] **H1** I ran the tests\n"
         "- [x] **A1** A new session checked it. Model, if not one of the above:\n\nAI-Review-Findings: none\n")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("a.py", ["a"])
    r.commit("init\n\n" + D0 + "AI-Review: A0\n")
    return r


def test_a_names_line_next_to_ticked_boxes_fails_before_the_merge(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["b"])
    repo.commit("change")
    d = tmp_path / "d.md"
    d.write_text(BOXES)
    code, out = repo.cli("lint", "--declare-from", str(d), "--author", "jane", "--base", "main")
    assert code == 0, out
    d.write_text(BOXES + "AI-Reviewed-by: GPT-6 (OpenAI)\n")
    code, out = repo.cli("lint", "--declare-from", str(d), "--author", "jane", "--base", "main")
    assert code == 1 and "its AI-Reviewed-by line isn't read next to ticked level boxes" in out, out


def test_a_names_line_next_to_ticked_boxes_stays_ignored_in_history(repo):
    repo.write("b.py", ["b"])
    repo.commit("Feature (#2)\n\n" + BOXES + "AI-Reviewed-by: GPT-6 (OpenAI)\n")
    code, out = repo.cli("lint")
    assert code == 0, out


# ---------------------------------------------------------------- the word Model (finding 13, third bullet)
@pytest.mark.parametrize("text, names", [
    ("**A2** Model and report: GPT-6 (OpenAI), r.md", ("GPT-6 (OpenAI), r.md",)),
    ("**A2** Model-based check by GPT-6. Notes: looked fine", ("looked fine",)),  # Model-based has the word
    ("**A2** Models: GPT-6", ()), ("**A2** MODEL: GPT-6", ()), ("**A2** _Model_: GPT-6", ()),
    ("**A2** Model: ", ()), ("**A2** a Model and then: GPT-6: r.md", ("GPT-6: r.md",)),
])
def test_the_reviewer_is_the_text_after_the_first_colon_after_the_word_model(text, names):
    assert ai_review(f"- [x] **G0** x\n- [x] **H1** y\n- [x] {text}\n") == ("A2", names)
