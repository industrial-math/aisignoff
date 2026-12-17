"""0.66.2: a negative min-tier is refused, a negative tier-diff stays allowed, and gc's refusal exits 2."""
import pytest

from aisignoff.gate import GateError, check, merge, parse
from test_gate import CATCH_ALL, RANKING, decl
from test_review_065_gc import attest_g, delete_g
from test_review_018 import HIST, no_ci  # noqa: F401


@pytest.mark.parametrize("kind,value", [
    ("develop", "-1"), ("review", "-1"), ("review", "{ A1 = 0, A2 = -1 }"), ("review", "{ A3 = -2 }")])
def test_a_negative_min_tier_is_refused(kind, value):
    """Tiers start at 0, so a minimum below it asks for nothing while it reads as a requirement."""
    text = RANKING + CATCH_ALL + f'\n[[{kind}]]\npath = "src/**"\nmin-tier = {value}\n'
    with pytest.raises(GateError) as e:
        parse(text, "gate.toml")
    n = 2  # the rule after the catch-all
    assert f"gate.toml [[{kind}]] {n}" in str(e.value) and "'min-tier'" in str(e.value) and "0 or more" in str(e.value)


@pytest.mark.parametrize("value", ["-1", "{ A1 = -1, A2 = -1, A3 = -1 }"])
def test_a_negative_tier_diff_lets_a_lower_reviewer_pass(value):
    """A negative tier-diff is allowed: a reviewer that many tiers below the writer's highest passes."""
    g = merge(None, parse(RANKING + CATCH_ALL + f'\n[[review]]\npath = "**"\ntier-diff = {value}\n', "gate.toml")[0])
    medium = "GPT Sol 6.2 (OpenAI) [effort=medium], reviews/r.md"  # tier 2, the writer is tier 3
    assert check(g, "a.py", decl(a="A2", reviewers=(medium,))) == []
    sonnet = "Claude Sonnet 6 (Anthropic), reviews/r.md"  # tier 1: two below
    assert any("needs tier 2" in p for p in check(g, "a.py", decl(a="A2", reviewers=(sonnet,))))


def test_a_negative_tier_diff_needs_no_ranking():
    """It asks for no tier, so a gate without [[model]] keeps it."""
    text = 'version = 1\ninherit = false\n' + CATCH_ALL + '\n[[review]]\npath = "**"\ntier-diff = -1\n'
    assert merge(None, parse(text, "gate.toml")[0]).review[-1].tier_diff == -1


def test_gc_that_would_change_other_entries_exits_2(tmp_path):
    """gc can't do what was asked, as with entries written as an inline array: exit 2, nothing deleted."""
    r = attest_g(tmp_path, HIST)
    path = r.d / "SIGNOFF.toml"
    path.write_text(path.read_text().replace('"alice"', '"""alice\n[QA]"""'))
    delete_g(r)
    before = path.read_bytes()
    for args in (["gc", "--dry-run"], ["gc"]):
        code, out = r.cli(*args)
        assert code == 2 and "aisignoff gc: " in out and "nothing was deleted" in out, out
        assert path.read_bytes() == before
