"""0.38.0, the review of 0.37.0 for 1.0 (contract 2): how a key line's value is read (contract 4.3). The value is the
text after the colon without leading and trailing spaces and tabs; no other whitespace is trimmed, so a level followed
by a no-break space or a form feed is an invalid level. HTML comments are replaced by a space first, and names are
compared exactly."""
import json

import pytest

from aisignoff.history import parse_trailers
from test_review_018 import Repo

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')


def levels(text):
    pieces = parse_trailers(text, "m")
    return {i: (p.level, p.names) for i, p in pieces.items()}


@pytest.mark.parametrize("value", ["G3", "G3  ", "G3\t", "\tG3", "   G3", "G3 <!-- c -->", "<!-- c -->G3"])
def test_spaces_tabs_and_comments_around_a_level_are_trimmed(value):
    assert levels(f"AI-Generation:{value}\nAssisted-by: M\n")[0] == ("G3", ("M",))


@pytest.mark.parametrize("after", ["\u00a0", "\f", "\v", "\u2003", "\u3000"])
def test_other_whitespace_is_part_of_the_value(after):
    assert levels(f"AI-Generation: G3{after}\nAssisted-by: M\n")[0][0] == f"G3{after}"


def test_names_are_compared_exactly_after_trimming():
    got = levels("Human-Review: H1\nReviewed-by: Jane\nReviewed-by: jane\nReviewed-by: Jane \t\n"
                 "Reviewed-by: Jane\u00a0\n")
    assert got[1] == ("H1", ("Jane", "jane", "Jane\u00a0"))


def test_a_landed_level_with_a_no_break_space_is_an_invalid_declaration(tmp_path):
    (tmp_path / "r").mkdir()
    repo = Repo(tmp_path / "r", TOML)
    repo.write("x.py", ["x"])
    repo.commit("X\n\nAI-Generation: G3\u00a0\nAssisted-by: M\nHuman-Review: H1\nReviewed-by: Jane\n")
    code, out = repo.cli("report", "--json")
    f = next(f for f in json.loads(out)["files"] if f["path"] == "x.py")
    assert f["AI-Generation"] == "G3\u00a0" and f["errors"], f
    assert repo.cli("lint")[0] == 1
