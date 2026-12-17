"""pr-body names every model it is given where the check before the merge reads it, or prints nothing (0.63.0)."""
import pytest

from aisignoff import prbody
from aisignoff.history import parse_message
from pr_check import check_pr
from test_review_018 import no_ci  # noqa: F401
from test_split_checks import GATE, proposal

TEMPLATE = ".github/PULL_REQUEST_TEMPLATE.md"
RULES = '\n[[develop]]\npath = "**"\nmin-tier = 3\n[[review]]\npath = "**"\n'
RANKING = "".join(f'[[model]]\nname = "{name}"\nvendor = "Corp"\ntier = {tier}\n' for name, tier in (("High", 4), ("Low", 1)))
EXAMPLES = {"comment": "<!-- Example\n{}\n-->", "fence": "```markdown\n{}\n```", "indented": "Example:\n\n    {}",
            "before": "{}"}
LOW, HIGH = "- [ ] **Low** (Corp) [effort=]", "- [ ] **High** (Corp) [effort=]"


def body(r, template, *args):
    """(exit code, stdout, stderr) of pr-body with a template."""
    import subprocess
    import sys
    r.write(TEMPLATE, [template])
    run = subprocess.run([sys.executable, "-m", "aisignoff", "pr-body", "--offline", *args], cwd=r.d,
                         capture_output=True, text=True)
    return run.returncode, run.stdout, run.stderr


def project(tmp_path, monkeypatch, models=RANKING):
    r = proposal(tmp_path, monkeypatch, **{GATE: "version = 1\ninherit = false\n" + models + RULES})
    r.write("f.py", ["edit"])
    r.commit("edit")
    return r


@pytest.mark.parametrize("example", EXAMPLES)
def test_a_box_that_nobody_reads_is_not_ticked(tmp_path, monkeypatch, example):
    r = project(tmp_path, monkeypatch)
    template = "\n".join([EXAMPLES[example].format(LOW), "- [x] **G3**", HIGH, LOW, "- [ ] **Other:**", "- [x] **H1**"])
    code, out, err = body(r, template, "--model", "High", "--model", "Low", "--effort", "high")
    assert code == 0, err
    assert out.count("[x] **Low** (Corp) [effort=high]") == 1 and out.count("[x] **High** (Corp) [effort=high]") == 1
    assert parse_message(out, "Dev", "it")[0][0].names == ("High (Corp) [effort=high]", "Low (Corp) [effort=high]")
    description = tmp_path / "body"
    description.write_text(out)
    r.g("checkout", "-q", "--", ".")  # the template
    code, out = check_pr(r, description)
    assert code == 1 and "'Low (Corp) [effort=high]' is tier 1" in out, out


def test_the_closest_box_counts_also_when_it_is_taken(tmp_path, monkeypatch):
    """Nova 2.1.1 is the ranking's Nova 2.1 of Hi. With that box ticked already, it took the box of Nova 2, and Lo's
    name with it."""
    r = project(tmp_path, monkeypatch, '[[model]]\nname = "Nova"\nversion = "2.1"\nvendor = "Hi"\ntier = { high = 4, low = 1 }\n'
                '[[model]]\nname = "Nova"\nversion = "2"\nvendor = "Lo"\ntier = 4\n')
    template = "\n".join(["- [x] **G3**", "- [ ] **Nova 2.1** (Hi) [effort=]", "- [ ] **Nova 2** (Lo) [effort=]",
                          "- [ ] **Other:**", "- [x] **H1**"])
    models = ("--model", "Nova 2.1 (Hi) [effort=high]", "--model", "Nova 2.1.1 [effort=low]")
    code, out, err = body(r, template, *models)
    assert code == 0 and "- [x] **Other:** Nova 2.1.1 [effort=low]" in out and "(Lo) [effort=]" in out, out + err
    assert "names another --model already" in err
    description = tmp_path / "body"
    description.write_text(out)
    r.g("checkout", "-q", "--", ".")
    code, shown = check_pr(r, description)
    assert code == 1 and "'Nova 2.1.1 [effort=low]' is tier 1" in shown, shown
    # without the box Other there is no place for it
    code, out, err = body(r, template.replace("- [ ] **Other:**\n", ""), *models)
    assert code == 2 and out == "" and "no place that names Nova 2.1.1 [effort=low]" in err, out + err


@pytest.mark.parametrize("template", [
    "## What\n\n## Why",  # no declaration fields
    "- [ ] **G3**\n- [ ] **H1**\n- [ ] **High** (Corp) [effort=]\n- [ ] **Other:**",  # below the H boxes
    "- [ ] **G3**\n- [ ] **H1**\nAssisted-by:",  # a line that isn't read next to ticked boxes
    "```\nAssisted-by:\n```",
    "- [ ] **G3**\n- [ ] **Other:** name and version of the model\n- [ ] **H1**"])
def test_a_template_without_a_place_for_the_model_stops_it(tmp_path, monkeypatch, template):
    r = project(tmp_path, monkeypatch)
    code, out, err = body(r, template, "--model", "High", "--effort", "high")
    assert code == 2 and out == "" and "names High as a writer" in err, out + err
    assert body(r, template)[0] == 0


@pytest.mark.parametrize("template", ["- [ ] **G3**\n- [ ] **Other:** <!-- name it -->\n- [ ] **H1**",
                                      "AI-Generation:\nAssisted-by:\nHuman-Review:", prbody.FALLBACK])
def test_every_model_has_its_place(tmp_path, monkeypatch, template):
    r = project(tmp_path, monkeypatch)
    models = ["Claude Opus 5.5 (Anthropic)", "GPT Sol 6.2 (OpenAI) [effort=xhigh]", "Nova 3"]
    code, out, err = body(r, template, *(x for m in models for x in ("--model", m)), "--effort", "high",
                          "--responsible", "alice")
    assert code == 0, err
    filled = out.replace("[ ] **G3**", "[x] **G3**").replace("AI-Generation:", "AI-Generation: G3")
    names = parse_message(filled, "Dev", "it")[0][0].names
    assert [n.strip() for name in names for n in name.split(",")] == [
        "Claude Opus 5.5 (Anthropic) [effort=high]", "GPT Sol 6.2 (OpenAI) [effort=xhigh]", "Nova 3 [effort=high]"]


def test_one_place_names_one_model():
    text = "- [ ] **G3**\n- [x] **Nova 2** [effort=high]\n- [ ] **H1**"
    assert prbody.missing_models(text, ["Nova 2"], "high") == []
    assert prbody.missing_models(text, ["Nova 2", "Nova 2"], "high") == ["Nova 2"]
    assert prbody.missing_models(text, ["Nova 2"], "low") == ["Nova 2"]
