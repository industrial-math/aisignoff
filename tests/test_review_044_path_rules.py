"""Which rule judges what (0.44.0, Claude Opus's second and third finding of the review of 0.43.0): each line a change
lands is judged with the gate's rules of its own path, so the last rule that matches a file counts, and a later rule
for docs/** relaxes what ** asks for a change that only touches docs/. The description as a whole is judged with the
rules for ** only when the change lands no line, and then without min-ai, which judges the lines a change adds."""
import pytest

from test_reviews_0331 import D0, desc, repo  # noqa: F401

RANKING = '''version = 1
inherit = false

[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "6"
tier = 3

[[model]]
name = "Claude Haiku"
vendor = "Anthropic"
version = "4"
tier = 1
'''
RULES = RANKING + '''
[[develop]]
path = "**"
min-tier = 2

[[develop]]
path = "docs/**"
min-tier = 0

[[review]]
path = "**"
min-human = "H1"
min-ai = "A1"

[[review]]
path = "docs/**"
'''
HAIKU_H0 = "AI-Generation: G3\nAssisted-by: Claude Haiku 4 (Anthropic)\nHuman-Review: H0\nReviewed-by: Jane\n"


@pytest.fixture
def gated(repo):
    repo.write(".github/aisignoff-gate.toml", [RULES])
    repo.write("docs/d.md", ["doc"])
    repo.write("src/s.py", ["code"])
    repo.commit("gate\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    return repo


def check(repo, tmp_path, text=HAIKU_H0):
    return repo.cli("lint", "--declare-from", desc(tmp_path, text), "--base", "main")


def test_a_later_path_rule_relaxes_the_catch_all(gated, tmp_path):
    # min-tier 0, no min-human and no min-ai for docs/**: a docs-only change by a tier-1 model, H0, no review
    gated.write("docs/d.md", ["doc", "more"])
    gated.commit("docs")
    code, out = check(gated, tmp_path)
    assert code == 0, out


def test_the_lines_of_other_paths_are_judged_by_theirs(gated, tmp_path):
    gated.write("docs/d.md", ["doc", "more"])
    gated.write("src/s.py", ["code", "more"])
    gated.commit("docs and code")
    code, out = check(gated, tmp_path)
    assert code == 1, out
    assert "below the tier 2" in out and "the gate needs at least H1 for src/s.py" in out, out
    assert "the gate needs at least A1 for src/s.py" in out, out
    # the description as a whole isn't judged by the ** rule as well
    assert "the pull request description: " not in out, out


def test_a_change_that_lands_no_line_is_judged_by_the_catch_all_without_min_ai(gated, tmp_path):
    gated.g("rm", "-q", "src/s.py")
    gated.commit("delete")
    code, out = check(gated, tmp_path)
    assert code == 1, out
    assert "the pull request description" in out and "below the tier 2" in out and "at least H1" in out, out
    assert "at least A1" not in out, out
    code, out = check(gated, tmp_path, "AI-Generation: G3\nAssisted-by: Claude Opus 6 (Anthropic)\n"
                                       "Human-Review: H1\nReviewed-by: Jane\n")
    assert code == 0, out


def test_a_whitespace_only_change_lands_no_line(gated, tmp_path):
    # ignore-whitespace is on by default: the line keeps its owner, so min-ai has nothing to judge
    gated.write("src/s.py", ["  code"])
    gated.commit("indent")
    code, out = check(gated, tmp_path, "AI-Generation: G3\nAssisted-by: Claude Opus 6 (Anthropic)\n"
                                       "Human-Review: H1\nReviewed-by: Jane\n")
    assert code == 0, out
