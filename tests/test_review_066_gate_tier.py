"""0.66.0: a tier of the ranking is an integer of 0 or more. A rule that gives only its path asks for tier 0, so a model
with a negative tier was ranked and could still write nowhere."""
import pytest

from aisignoff.gate import GateError, parse
from test_review_018 import no_ci  # noqa: F401
from test_split_checks import GATE, check, proposal

HEAD = "version = 1\ninherit = false\n"
RULES = '[[develop]]\npath = "**"\n[[review]]\npath = "**"\n'


def ranking(tier):
    return HEAD + f'[[model]]\nname = "Nova"\ntier = {tier}\n' + RULES


@pytest.mark.parametrize("tier", ["-1", "1.0", "true", '"1"', "{}", "{ high = 1, low = -1 }", "{ high = 1.0 }",
                                  "{ high = true }"])
def test_a_tier_is_an_integer_of_0_or_more(tier):
    with pytest.raises(GateError, match="must be an integer of 0 or more"):
        parse(ranking(tier), "gate")


@pytest.mark.parametrize("tier", ["0", "3", "{ low = 0, high = 3 }"])
def test_zero_and_more_are_tiers(tier):
    assert parse(ranking(tier), "gate")[0].models


@pytest.mark.parametrize("value", ["0.0", "true", '"1"'])
def test_the_integers_of_a_rule(value):
    for rule in (f"[[develop]]\npath = \"x\"\nmin-tier = {value}\n", f"[[review]]\npath = \"x\"\ntier-diff = {value}\n",
                 f"[[review]]\npath = \"x\"\nmin-tier = {{ A2 = {value} }}\n"):
        with pytest.raises(GateError, match="must be an integer"):
            parse(HEAD + RULES + rule, "gate")


def test_the_check_refuses_a_proposed_gate_with_a_negative_tier(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{GATE: ranking(0)})
    r.write(GATE, ranking(-1).splitlines())
    r.commit("gate")
    assert "must be an integer of 0 or more" in check(r, (1, 1))["candidate"]["output"]
