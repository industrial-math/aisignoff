"""0.68.1: lint's hint where a landed pull request lacks a level (the merge box held an older description).

The incident: the H box was ticked in the description, the check before the merge passed, but the squash message
was the earlier text with the H boxes unticked. lint fails on the default branch as before, and now says once that
the message may be older than the description, with the correction to make."""
from importlib.resources import files

from aisignoff.history import LANDED_OLDER_URL
from test_review_018 import HIST, Repo, no_ci  # noqa: F401

HINT = "may be older than the description"


def template_body(h_ticked: bool = False) -> str:
    """The package's template as the author filled it in: G3 and the model ticked, H as given."""
    text = (files("aisignoff") / "templates" / "pull_request_template.md").read_text()
    text = text.replace("{{models}}", "- [x] **Claude Opus 5.5** (Anthropic) [effort=medium]\n")
    text = text.replace("- [ ] **G3**", "- [x] **G3**")
    return text.replace("- [ ] **H1**", "- [x] **H1**") if h_ticked else text


def landed(tmp_path, subject, body, name="repo"):
    d = tmp_path / name
    d.mkdir()
    r = Repo(d)
    r.write("a.py", ["a"])
    r.write("b.py", ["b"])
    sha = r.commit(f"{subject}\n\n{body}")
    return r, sha


def test_a_squash_with_the_h_boxes_unticked_fails_and_hints_once(tmp_path):
    r, sha = landed(tmp_path, "Add the solver (#92)", template_body())
    code, out = r.cli("lint")
    assert code == 1, out
    assert "declares levels, but no Human-Review" in out
    hints = [line for line in out.splitlines() if HINT in line]
    assert len(hints) == 1, out  # one line for the commit, not one per file
    assert hints[0].startswith("! ") and sha[:7] in hints[0]
    assert f"aisignoff correct {sha[:7]}" in hints[0] and '-H H<n> --reviewed-by "<name>"' in hints[0]
    assert "-g G<n>" not in hints[0] and LANDED_OLDER_URL in hints[0]


def test_the_template_alone_marks_a_pull_request(tmp_path):
    """A subject without "(#N)" (a host that doesn't add it): the unticked H boxes still show the template."""
    r, _ = landed(tmp_path, "Add the solver", template_body())
    code, out = r.cli("lint")
    assert code == 1 and out.count(HINT) == 1, out


def test_a_commit_without_the_signs_of_a_pull_request_gets_no_hint(tmp_path):
    r, _ = landed(tmp_path, "Add the solver", "AI-Generation: G3\nAssisted-by: Claude Opus 5.5 (Anthropic)\n")
    code, out = r.cli("lint")
    assert code == 1 and "declares levels, but no Human-Review" in out and HINT not in out, out


def test_ticked_boxes_or_a_correction_give_no_hint(tmp_path):
    r, _ = landed(tmp_path, "Add the solver (#92)", template_body(h_ticked=True))
    code, out = r.cli("lint")
    assert code == 0 and HINT not in out, out
    r, sha = landed(tmp_path, "Add the solver (#92)", template_body(), "two")
    code, out = r.cli("correct", sha, "-H", "H1", "--reviewed-by", "Dev")
    assert code == 0, out
    r.commit("Correct the review of the solver\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Dev\n")
    code, out = r.cli("lint")
    assert code == 0 and HINT not in out, out


def test_the_hint_is_lints_only(tmp_path):
    """report --json keeps its notes and problems: the hint is a line of lint's output (contract 10)."""
    r, _ = landed(tmp_path, "Add the solver (#92)", template_body())
    code, out = r.cli("report", "--json")
    assert HINT not in out, out
