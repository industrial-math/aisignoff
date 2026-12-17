"""0.58.0: pr-body ticks a box only for a name that the gate would take for it: a name without a version ticks no box
of a version, which would declare a model nobody named."""
import pytest

from aisignoff import prbody
from aisignoff.gate import find, parse, parse_name
from test_review_018 import Repo, no_ci  # noqa: F401
from test_split_checks import GATE, proposal

TEMPLATE = "- [x] **G3**\n- [ ] **Nova**\n- [ ] **Nova 2** (Lab)\n- [ ] **Nova 2.3** (Lab)\n- [ ] **Other:**\n- [x] **H1**\n"
NO_PLAIN = TEMPLATE.replace("- [ ] **Nova**\n", "")


def ticked(template, model):
    text, notes = prbody.with_models(template, [model], None)
    return [line for line in text.split("\n") if line.startswith("- [x] **") and "[x] **G" not in line
            and "[x] **H" not in line], notes


@pytest.mark.parametrize("model,line", [
    ("Nova", "- [x] **Nova**"), ("Nova (Lab)", "- [x] **Nova** (Lab)"), ("Nova 2", "- [x] **Nova 2** (Lab)"),
    ("Nova 2.1", "- [x] **Nova 2.1** (Lab)"), ("Nova 2.3.1", "- [x] **Nova 2.3.1** (Lab)"),
    ("nova 3 (Lab)", "- [x] **Nova 3** (Lab)"), ("Nova 2 (Other Lab)", "- [x] **Nova 2** (Other Lab)")])
def test_the_box_of_the_model(model, line):
    assert ticked(TEMPLATE, model)[0] == [line]


def test_a_name_without_a_version_goes_into_other_and_says_so():
    lines, notes = ticked(NO_PLAIN, "Nova")
    assert lines == ["- [x] **Other:** Nova"]
    assert any("gives no version" in n for n in notes)
    lines, notes = ticked(NO_PLAIN, "Nova 3")
    assert lines == ["- [x] **Other:** Nova 3"] and not any("gives no version" in n for n in notes)


@pytest.mark.parametrize("model", ["Nova", "Nova 2", "Nova 2.1", "Nova 2.3", "Nova 3", "Nova 2 (X)", "NOVA  2 (lab)"])
def test_the_box_is_the_gates_entry(model):
    gate, _ = parse('version = 1\n[[model]]\nname = "Nova"\nversion = "2"\nvendor = "Lab"\ntier = 1\n'
                    '[[model]]\nname = "Nova"\nversion = "2.3"\nvendor = "Lab"\ntier = 2\n', "gate")
    in_box = not ticked(NO_PLAIN, model)[0][0].startswith("- [x] **Other:**")
    assert in_box is (find(gate, parse_name(model)) is not None)


def test_the_body_declares_no_higher_tier_than_the_model_given(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{
        GATE: 'version = 1\ninherit = false\n[[model]]\nname = "Nova"\ntier = 0\n[[model]]\nname = "Nova"\n'
              'version = "2"\ntier = 4\n[[develop]]\npath = "**"\nmin-tier = 3\n[[review]]\npath = "**"\n',
        ".github/pull_request_template.md": TEMPLATE})
    r.write("f.py", ["edit"])
    r.commit("edit")
    for model, status in (("Nova", 1), ("Nova 2.1", 0)):
        body = tmp_path / "body"
        body.write_text(prbody.with_models(TEMPLATE, [model], None)[0])
        rc, out = r.cli("check-pr", "--base", "main", "--topic", "topic", "--declare-from", str(body), "--author", "Dev")
        assert rc == status, out
        assert ("is tier 0" in out) is bool(status)
