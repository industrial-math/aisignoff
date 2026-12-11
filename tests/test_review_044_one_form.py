"""One form per description (0.44.0, GPT Sol's fifth finding of the review of 0.43.0). Before the merge, a description
that gives an axis both as a level line and as a ticked level box fails, whatever the two say: the boxes' human review
names the commit's author, so two forms that agree before the merge (lint --author, a login) can differ once landed
(the author's name and email). Landed messages keep the rule of 0.36: an error only where the two differ."""
from test_reviews_0331 import desc, repo  # noqa: F401

BOXES = "- [x] **G2** AI-generated\n- [x] **Claude Opus 6** (Anthropic)\n- [x] **H1** I ran the tests\n\n"
HUMAN_LINE = "Human-Review: H1\nReviewed-by: Jane\n"


def changed(repo):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["b"])
    repo.commit("b")


def test_a_human_review_in_both_forms_fails_also_when_they_agree(repo, tmp_path):
    changed(repo)
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, BOXES + HUMAN_LINE), "--author", "Jane",
                         "--base", "main")
    assert code == 1 and "it gives Human-Review both as a key line and as a ticked box: use one form" in out, out
    assert "AI-Generation both" not in out, out


def test_one_form_per_axis_passes(repo, tmp_path):
    changed(repo)
    for text in (BOXES, "AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\n" + HUMAN_LINE):
        code, out = repo.cli("lint", "--declare-from", desc(tmp_path, text), "--author", "Jane", "--base", "main")
        assert code == 0, out


def test_an_unticked_template_next_to_key_lines_is_one_form(repo, tmp_path):
    changed(repo)
    text = BOXES.replace("[x]", "[ ]") + "AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\n" + HUMAN_LINE
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, text), "--author", "Jane", "--base", "main")
    assert code == 0, out


def test_a_landed_message_with_both_forms_alike_stays_valid(repo):
    repo.write("b.py", ["b"])
    repo.commit("b\n\n" + BOXES.replace("- [x] **H1** I ran the tests\n", "") + "AI-Generation: G2\n"
                "Assisted-by: Claude Opus 6 (Anthropic)\n" + HUMAN_LINE)
    code, out = repo.cli("lint")
    assert code == 0, out
