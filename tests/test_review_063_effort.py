"""The effort of a model is no part of which model it is (0.63.0): a review by the model that wrote the content stays
one at another effort, with and without a ranking. The gate's tiers go on reading it."""
import pytest

from aisignoff.model import AIR, Declaration, _model_words, validate
from pr_check import check_pr
from test_review_018 import no_ci  # noqa: F401
from test_split_checks import GATE, STRICT, proposal


def same(reviewer, *writers):
    d = Declaration.from_mapping({"AI-Generation": "G3", "Human-Review": "H1", "AI-Review": "A2", "Assisted-by": list(writers),
                                  "Reviewed-by": ["Dev"], "AI-Reviewed-by": [reviewer]}, "test")
    return any("names only models that wrote it" in e and AIR in e.axes for e in validate(d, gate=True))


@pytest.mark.parametrize("effort", ["low", "high", "xhigh", "ultra", "none", "pro", ""])
def test_the_effort_makes_no_other_model(effort):
    assert same(f"GPT-5.5 (OpenAI) [effort={effort}]", "GPT-5.5 (OpenAI)")
    assert same("GPT-5.5 (OpenAI), new session", f"GPT-5.5 (OpenAI) [effort={effort}]")
    assert same(f"Claude Opus 5.5 [effort={effort}], new session", "Claude Opus 5.5 (Anthropic) [effort=medium]")
    assert not same(f"GPT Sol 6 (OpenAI) [effort={effort}]", "Claude Opus 5.5 (Anthropic) [effort=xhigh]")


@pytest.mark.parametrize("tuning", ["[Effort = xhigh]", "[effort=xhigh; context=long]", "[context=long, effort=xhigh]"])
def test_other_spellings(tuning):
    assert same(f"Nova {tuning}", "Nova") and same("Nova", f"Sol, Nova {tuning}")


def test_other_words_still_tell_models_apart():
    assert _model_words("Nova [xhigh]") == {"nova", "xhigh"}  # no effort as the ranking writes it
    assert not same("Nova Pro [effort=xhigh]", "Nova")


@pytest.mark.parametrize("effort", ["high", "xhigh"])
def test_the_check_refuses_it(tmp_path, monkeypatch, effort):
    r = proposal(tmp_path, monkeypatch, **{GATE: STRICT.replace("A1", "A2")})
    r.write("f.py", ["edit"])
    r.commit("edit")
    r.write("reviews/r.toml", ["[[attestations]]", 'commit = "self"', 'path = "f.py"', f'blob = "{r.g("rev-parse", "HEAD:f.py")}"',
                               'AI-Review = "A2"', f'AI-Reviewed-by = "GPT-5.5 (OpenAI) [effort={effort}]"',
                               'AI-Review-Report = "https://example.org/review"', 'AI-Review-Findings = "none"'])
    r.commit("review")
    description = tmp_path / "body"
    description.write_text("AI-Generation: G3\nHuman-Review: H1\nAssisted-by: GPT-5.5 (OpenAI)\nReviewed-by: Dev\n")
    code, out = check_pr(r, description)
    assert code == 1 and "names only models that wrote it" in out, out
