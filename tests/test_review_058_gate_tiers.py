"""0.58.0: a gate that can't mean what it says is refused: a tier asked for where nothing has one, and an effort with
two tiers."""
import pytest

from aisignoff import gate
from aisignoff.gate import GateError, merge, parse
from test_review_018 import Repo, no_ci  # noqa: F401
from test_split_checks import GATE, check, proposal

HEAD = "version = 1\ninherit = false\n"
PLAIN = '[[develop]]\npath = "**"\n[[review]]\npath = "**"\n'
MODEL = '[[model]]\nname = "Claude Opus"\nversion = "5"\ntier = 2\n'
TIERS = ['[[develop]]\npath = "src/**"\nmin-tier = 1\n', '[[review]]\npath = "**"\nmin-tier = 2\n',
         '[[review]]\npath = "x"\ntier-diff = 1\n', '[[review]]\npath = "**"\nmin-tier = { A1 = 0, A3 = 2 }\n',
         '[[review]]\npath = "**"\ntier-diff = { A2 = 1 }\n']


def rules(*texts):
    org, repo = [parse("version = 1\n" + t, name)[0] for t, name in zip(texts, ("org", "repo"))]
    return merge(org, repo)


@pytest.mark.parametrize("rule", TIERS)
def test_a_tier_needs_a_ranking_in_one_of_the_files(rule):
    for texts in ((PLAIN + rule, ""), (PLAIN, rule), ("", PLAIN + rule)):
        with pytest.raises(GateError, match=r"asks for a tier, but the gate \(org, repo\) has no \[\[model\]\]"):
            rules(*texts)
    for texts in ((MODEL + PLAIN, rule), (PLAIN + rule, MODEL)):
        assert rules(*texts).models


def test_the_defaults_and_lower_values_ask_for_nothing():
    for rule in ('[[develop]]\npath = "**"\nmin-tier = 0\n', '[[review]]\npath = "**"\nmin-tier = 0\ntier-diff = 0\n',
                 '[[review]]\npath = "**"\nmin-tier = { A2 = 0 }\ntier-diff = { A1 = -10, A2 = 0 }\nmin-ai = "A1"\n'):
        assert not rules(PLAIN, rule).models


def test_an_effort_has_one_tier():
    model = '[[model]]\nname = "Nova"\ntier = {{ {} }}\n'
    for twice in ("high = 1, High = 3", "HIGH = 1, low = 0, high = 1"):
        with pytest.raises(GateError, match="'high' twice"):
            parse(HEAD + model.format(twice), "gate")
    got, _ = parse(HEAD + model.format("High = 3, low = 1") + 'default-effort = "HIGH"\n', "gate")
    assert got.models[0].tiers == {"high": 3, "low": 1} and got.models[0].tier(None) == 3


def test_the_check_stops_on_the_targets_gate_and_fails_the_candidates(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{GATE: HEAD + PLAIN + TIERS[0]})
    r.write("f.py", ["edit"])
    r.commit("edit")
    body = tmp_path / "description"
    out = check(r, (1, 0))["candidate"]["output"]
    assert "asks for a tier" in out and "can't be used as the gate's rules" in out
    code, out = r.cli("lint", "--base", "main", "--declare-from", str(body), "--author", "Dev")
    assert code == 2 and "asks for a tier" in out and "correct .github/aisignoff-gate.toml by a commit" in out


def test_the_gate_init_writes_is_usable_as_it_is(tmp_path):
    r = Repo(tmp_path)
    (tmp_path / "SIGNOFF.toml").unlink()
    code, out = r.cli("init", "--history")
    assert code == 0, out
    text = (tmp_path / GATE).read_text()  # no remote: no organisation's default, so the rules are live
    written = gate.rules(tmp_path, text)
    assert not written.models and "asks for no tier" in gate.summary(written)
    ranked = text.replace("min-tier = 0\n# min-tier", "min-tier") + MODEL
    assert gate.rules(tmp_path, ranked).rule("review", "x").by_level["min-tier"] == {"A1": 0, "A2": 2, "A3": 2}
