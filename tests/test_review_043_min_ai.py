"""A minimum AI review and changes that land no line (0.43.0, GPT Sol's second finding of the review of 0.42.0):
min-ai of a [[review]] rule judges the lines a change lands. The description as a whole is checked against the
catch-all rule's min-ai only when the change lands at least one line (or unit) outside the review folder; a change that
lands none (it only deletes files, or only changes files that need no declaration) meets it. min-human and the tiers
are checked as before. Since 0.44.0, a change that lands a line is judged on each line with its path's rules, and the
description with the catch-all rule only when it lands none (test_review_044_path_rules)."""
import pytest

from test_reviews_0331 import D0, desc, repo  # noqa: F401

GATE = '''version = 1
inherit = false

[[develop]]
path = "**"

[[review]]
path = "**"
min-ai = "A1"
'''


@pytest.fixture
def gated(repo):
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.write("keep.py", ["keep", "two", "three"])
    repo.write("obsolete.py", ["obsolete"])
    repo.write("notes.txt", ["notes"])
    text = (repo.d / "SIGNOFF.toml").read_text().replace("version = 4\n", 'version = 4\nexclude = ["notes.txt"]\n', 1)
    (repo.d / "SIGNOFF.toml").write_text(text)
    repo.commit("gate\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    return repo


def check(repo, tmp_path, *extra, text=D0):
    return repo.cli("lint", "--declare-from", desc(tmp_path, text), "--base", "main", *extra)


def test_a_change_that_only_deletes_a_file_meets_min_ai(gated, tmp_path):
    gated.g("rm", "-q", "obsolete.py")
    gated.commit("delete")
    code, out = check(gated, tmp_path)
    assert code == 0, out


def test_a_change_that_only_deletes_lines_meets_min_ai(gated, tmp_path):
    gated.write("keep.py", ["keep", "three"])
    gated.commit("fewer lines")
    code, out = check(gated, tmp_path)
    assert code == 0, out


def test_a_change_of_a_file_that_needs_no_declaration_meets_min_ai(gated, tmp_path):
    gated.write("notes.txt", ["notes", "more"])
    gated.commit("excluded")
    code, out = check(gated, tmp_path)
    assert code == 0, out


def test_a_change_that_deletes_the_gate_file_meets_min_ai(gated, tmp_path):
    gated.g("rm", "-q", ".github/aisignoff-gate.toml")
    gated.commit("no gate")
    # since 0.45.0 a protected change, which a maintainer lets through
    code, out = check(gated, tmp_path, "--allow-protected-change")
    assert code == 0, out


def test_a_change_that_lands_a_line_needs_it(gated, tmp_path):
    gated.g("rm", "-q", "obsolete.py")
    gated.write("keep.py", ["keep", "two", "three", "four"])
    gated.commit("delete, and a line")
    code, out = check(gated, tmp_path)
    # 0.44.0: judged on the line it lands, with the rule of its path (test_review_044_path_rules)
    assert code == 1 and "the gate needs at least A1 for keep.py" in out, out


def test_min_human_still_applies_to_a_change_that_lands_no_line(repo, tmp_path):
    repo.write(".github/aisignoff-gate.toml", [GATE.replace('min-ai = "A1"', 'min-human = "H2"')])
    repo.write("obsolete.py", ["obsolete"])
    repo.commit("gate\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.g("rm", "-q", "obsolete.py")
    repo.commit("delete")
    code, out = check(repo, tmp_path)
    assert code == 1 and "the gate needs at least H2 for this change" in out, out
