"""A name without a vendor that matches several equally specific models is an error (0.60.0). The first one of the file
counted before, so its position chose the tier, and pr-body wrote its vendor into the declaration."""
import json

import pytest

from aisignoff import gate, prbody
from aisignoff.model import Declaration
from test_review_018 import no_ci  # noqa: F401
from test_split_checks import GATE, proposal

HI = '[[model]]\nname = "Nova"\nversion = "2"\nvendor = "Hi"\ntier = 4\n'
LO = '[[model]]\nname = "Nova"\nversion = "2"\nvendor = "Lo"\ntier = 1\n'
NEWER = '[[model]]\nname = "Nova"\nversion = "2.1"\nvendor = "Hi"\ntier = 3\n'
RULES = '[[develop]]\npath = "**"\nmin-tier = 3\n[[review]]\npath = "**"\n'
HEAD = "version = 1\ninherit = false\n"
ORDERS = pytest.mark.parametrize("models", [HI + LO, LO + HI], ids=["hi first", "lo first"])


def body(name):
    return f"AI-Generation: G3\nHuman-Review: H1\nAssisted-by: {name}\nReviewed-by: Dev\n"


@pytest.fixture
def judged(tmp_path, monkeypatch):
    """(status, output) of check-pr and of the binding lint for a change that NAME wrote, with a ranking."""
    def run(models, name):
        r = proposal(tmp_path, monkeypatch, **{GATE: HEAD + models + RULES})
        r.write("f.py", ["two"])
        r.commit("edit")
        desc = tmp_path / "description"
        desc.write_text(body(name))
        args = ("--base", "main", "--declare-from", str(desc), "--author", "Dev")
        split, out = r.cli("check-pr", "--topic", "topic", "--landing-branch", "main", *args)
        legacy, text = r.cli("lint", *args)
        return (split, json.loads(out)["candidate"]["output"]), (legacy, text)
    return run


@ORDERS
def test_a_missing_vendor_fails_in_either_order(judged, models):
    for status, out in judged(models, "Nova 2"):
        assert status == 1 and "Nova 2 (Hi)" in out and "Nova 2 (Lo)" in out and "vendor" in out, out


@ORDERS
@pytest.mark.parametrize("name,expected", [("Nova 2 (Hi)", 0), ("Nova 2 (Lo)", 1), ("Nova 2.3 (Hi)", 0)])
def test_a_named_vendor_decides(judged, models, name, expected):
    assert [status for status, _ in judged(models, name)] == [expected, expected]


def test_a_more_specific_match_is_unique(judged):
    assert [status for status, _ in judged(HI + LO + NEWER, "Nova 2.1")] == [0, 0]


def test_a_single_match_needs_no_vendor(judged):
    assert [status for status, _ in judged(HI, "Nova 2")] == [0, 0]


@ORDERS
def test_a_reviewer_without_a_vendor_fails(models):
    rules = gate.merge(None, gate.parse(HEAD + models + RULES, GATE)[0])
    d = Declaration("G3", "H1", "A1", ["Nova 2 (Hi)"], ["Dev"], ["Nova 2, new session"])
    assert any("AI-Reviewed-by" in p and "vendor" in p for p in gate.check(rules, "f.py", d))


@ORDERS
def test_a_landed_writer_without_a_vendor_counts_like_an_unknown_one(models):
    """Its name is history: no error, no tier for the reviewer to reach, and still the same model as itself."""
    rules = gate.merge(None, gate.parse(HEAD + models + RULES, GATE)[0])
    def review(reviewer):
        d = Declaration("G3", "H1", "A2", ["Nova 2"], ["Dev"], [reviewer])
        return gate.check(rules, "f.py", d, "review")
    assert any("different model" in p for p in review("Nova 2 (Lo)"))
    rules.models.append(gate.Model("Sol", None, (6,), {None: 0}, "test"))
    assert review("Sol 6") == []


@pytest.mark.parametrize("org,repo", [(HI, LO), (LO, HI)], ids=["hi inherited", "lo inherited"])
def test_the_effective_ranking_counts(org, repo):
    """One vendor from the organisation's default, the other from the repository."""
    rules = gate.merge(gate.parse(HEAD + org + RULES, "org")[0], gate.parse(HEAD + repo + RULES, GATE)[0])
    _, tier, problems = gate.environment(rules, "Nova 2", "writer")
    assert tier is None and "vendor" in problems[0]
    assert gate.environment(rules, "Nova 2 (Hi)", "writer")[1:] == (4, [])


BOXES = {"Hi": "- [ ] **Nova 2** (Hi) [effort=]", "Lo": "- [ ] **Nova 2** (Lo) [effort=]",
         "none": "- [ ] **Nova 2** [effort=]"}


@pytest.mark.parametrize("order", [("Hi", "Lo"), ("Lo", "Hi"), ("Hi", "none"), ("none", "Hi")])
def test_the_template_never_chooses_a_vendor(order):
    text = "\n".join(BOXES[k] for k in order)
    with pytest.raises(prbody.PrBodyError, match="vendor"):
        prbody.with_models(text, ["Nova 2"], "high")
    ticked = prbody.with_models("\n".join(BOXES[k] for k in ("Lo", "Hi")), ["Nova 2 (Hi)"], "high")[0]
    assert ticked.split("\n") == [BOXES["Lo"], "- [x] **Nova 2** (Hi) [effort=high]"]


def test_an_earlier_model_does_not_decide_for_a_later_one():
    """Once the box of Hi is ticked, only the one of Lo is open: that is no answer to which vendor was meant."""
    with pytest.raises(prbody.PrBodyError, match="vendor"):
        prbody.with_models(f"{BOXES['Hi']}\n{BOXES['Lo']}", ["Nova 2 (Hi)", "Nova 2"], "high")


def test_boxes_of_one_vendor_stay_as_they_were():
    text = "\n".join([BOXES["Hi"], BOXES["Hi"], "- [ ] **Nova 2.1** (Lo) [effort=]"])
    assert prbody.with_models(text, ["Nova 2"], "high")[0].startswith("- [x] **Nova 2** (Hi) [effort=high]\n- [ ]")
    assert "- [x] **Nova 2.1** (Lo)" in prbody.with_models(text, ["Nova 2.1"], "high")[0]


def test_the_command_exits_2(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write(".github/pull_request_template.md", [BOXES["Hi"], BOXES["Lo"]])
    code, out = r.cli("pr-body", "--offline", "--model", "Nova 2", "--effort", "high")
    assert code == 2 and "Nova 2 (Hi)" in out and "Nova 2 (Lo)" in out and "- [" not in out, out
