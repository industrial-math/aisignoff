"""The gate (0.28.0): the ranking of model environments, the development and review rules by path, read from
.github/aisignoff-gate.toml of the default branch and the organisation's default, and checked before the merge
only."""
import pytest

from aisignoff import gate
from aisignoff.gate import GateError, Model, check, environment, find, merge, parse, parse_name
from aisignoff.history import parse_checkboxes
from aisignoff.model import Declaration
from pr_check import check_pr, protected
from test_review_018 import DECL, Repo, no_ci  # noqa: F401

RANKING = '''version = 1
inherit = false

[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "6"
tier = { medium = 2, high = 3, max = 3 }

[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "5"
tier = { high = 1, max = 2 }

[[model]]
name = "Claude Sonnet"
vendor = "Anthropic"
version = "6"
tier = 1

[[model]]
name = "GPT Sol"
vendor = "OpenAI"
version = "6.2"
tier = { medium = 2, high = 2, xhigh = 3 }
'''
CATCH_ALL = '''
[[develop]]
path = "**"
min-tier = 0

[[review]]
path = "**"
min-tier = 0
tier-diff = 0
'''


def rules(extra=""):
    return merge(None, parse(RANKING + CATCH_ALL + extra, "test")[0])


def decl(g="G3", assisted=("Claude Opus 6 (Anthropic) [effort=high]",), h="H1", a="A0", reviewers=()):
    return Declaration(g, h, a, tuple(assisted), ("Jane",), tuple(reviewers), "test")


# ---------------------------------------------------------------- the ranking
def test_names_carry_version_vendor_and_tuning():
    n = parse_name("GPT Sol 6.2 (OpenAI) [effort=xhigh, thinking=on], reviews/r.md")
    assert (n.name, n.vendor, n.version, n.tunings) == ("GPT Sol", "OpenAI", (6, 2), {"effort": "xhigh", "thinking": "on"})
    assert parse_name("Claude Opus (Anthropic)").version is None


def test_versions_match_by_their_given_digits_and_the_most_specific_wins():
    g = rules('''
[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "6.1"
tier = 1
''')
    assert find(g, parse_name("Claude Opus 6.3 (Anthropic)")).version == (6,)
    assert find(g, parse_name("Claude Opus 6.1.4 (Anthropic)")).version == (6, 1)
    assert find(g, parse_name("Claude Opus 5.5 (Anthropic)")).version == (5,)
    assert find(g, parse_name("Claude Opus 7 (Anthropic)")) is None
    assert find(g, parse_name("Claude Opus (Anthropic)")) is None  # which one? the version is needed
    assert find(g, parse_name("GPT Sol 6.1 (OpenAI)")) is None    # "6.2" is 6.2 only


def test_efforts_give_tiers_and_an_undeclared_effort_the_smallest():
    g = rules()
    assert environment(g, "Claude Opus 6 (Anthropic) [effort=max]", "writer")[1] == 3
    assert environment(g, "Claude Opus 6 (Anthropic)", "writer")[1] == 2
    _, tier, problems = environment(g, "Claude Opus 6 (Anthropic) [effort=low]", "writer")
    assert tier is None and "may not be used with effort low" in problems[0]
    assert environment(g, "Claude Sonnet 6 (Anthropic) [effort=low]", "writer")[1] == 1  # one tier: any effort


def test_a_version_has_one_tier_and_both_kinds_need_a_rule_for_everything():
    with pytest.raises(GateError, match="twice"):
        parse(RANKING + RANKING.split("\n", 2)[2], "test")
    with pytest.raises(GateError, match='no \\[\\[review\\]\\] rule for path = "\\*\\*"'):
        merge(None, parse(RANKING + CATCH_ALL.split("[[review]]")[0], "test")[0])
    with pytest.raises(GateError, match="unknown key"):
        parse(RANKING + CATCH_ALL + "\n[[model]]\nname = \"X\"\ntier = 1\neffort = 2\n", "test")


def test_the_repository_replaces_models_of_the_organisation_and_its_rules_come_last():
    org = parse(RANKING + CATCH_ALL, "org")[0]
    repo = parse('version = 1\n[[model]]\nname = "Claude Opus"\nvendor = "Anthropic"\nversion = "6"\ntier = 1\n'
                 '[[develop]]\npath = "src/**"\nmin-tier = 2\n', "repo")[0]
    g = merge(org, repo)
    assert find(g, parse_name("Claude Opus 6 (Anthropic)")).tiers == {None: 1}
    assert g.rule("develop", "src/a.py").min_tier == 2 and g.rule("develop", "docs/a.md").min_tier == 0


# ---------------------------------------------------------------- the rules
def test_develop_rules_by_path():
    g = rules('\n[[develop]]\npath = "src/**"\nmin-tier = 3\n')
    assert check(g, "docs/a.md", decl()) == []
    assert check(g, "src/a.py", decl()) == []  # tier 3 with effort high
    problems = check(g, "src/a.py", decl(assisted=("Claude Opus 6 (Anthropic) [effort=medium]",)))
    assert any("tier 2, below the tier 3" in p for p in problems)
    assert any("isn't a model of the gate's ranking" in p for p in check(g, "a", decl(assisted=("Mystery 1",))))
    assert check(g, "src/a.py", decl(g="G0", assisted=())) == []


def test_review_rules_compare_the_reviewer_with_the_writer():
    g = rules('\n[[review]]\npath = "src/**"\nmin-tier = 0\ntier-diff = 0\nmin-human = "H2"\n')
    sol = "GPT Sol 6.2 (OpenAI) [effort=xhigh], reviews/r.md"
    assert check(g, "a.py", decl(a="A2", reviewers=(sol,))) == []
    low = check(g, "a.py", decl(a="A2", reviewers=("GPT Sol 6.2 (OpenAI) [effort=medium], reviews/r.md",)))
    assert any("the reviewer is tier 2, and the gate needs tier 3" in p for p in low)
    same = check(g, "a.py", decl(a="A2", reviewers=("Claude Opus 6 (Anthropic) [effort=max], reviews/r.md",)))
    assert any("names only models that wrote it (by the gate's ranking)" in p for p in same)
    assert any("needs at least H2" in p for p in check(g, "src/a.py", decl(a="A2", reviewers=(sol,))))
    # a review one tier lower is enough where tier-diff says so
    g = rules('\n[[review]]\npath = "**"\ntier-diff = -1\n')
    assert check(g, "a.py", decl(a="A2", reviewers=("GPT Sol 6.2 (OpenAI) [effort=medium], reviews/r.md",))) == []


def test_review_tiers_by_level_as_init_suggests_them():
    # init writes no tier for A2 and A3 (it writes no ranking), but the line for a gate that has one
    text = gate.INIT_TEXT.replace("min-tier = 0\n# min-tier", "min-tier")
    g = rules(text.split("[[review]]", 1)[1].join(["\n[[review]]", ""]))
    opus_low = "Claude Opus 6 (Anthropic) [effort=medium], new session"   # tier 2
    sonnet = "Claude Sonnet 6 (Anthropic), new session"                  # tier 1
    writer = ("Claude Sonnet 6 (Anthropic)",)
    assert check(g, "a.py", decl(assisted=writer, a="A1", reviewers=(sonnet,))) == []      # A1: no minimum
    opus5 = "Claude Opus 5 (Anthropic) [effort=high], reviews/r.md"         # tier 1, another model
    assert any("needs tier 2 for an A2 review" in p
               for p in check(g, "a.py", decl(assisted=writer, a="A2", reviewers=(opus5,))))
    assert any("names only models that wrote it" in p
               for p in check(g, "a.py", decl(assisted=writer, a="A2", reviewers=(sonnet,))))
    assert check(g, "a.py", decl(assisted=writer, a="A2", reviewers=(opus_low + ", reviews/r.md",))) == []
    with pytest.raises(GateError, match="table of A1, A2 and A3"):
        parse(RANKING + CATCH_ALL + '\n[[review]]\npath = "x"\nmin-tier = { A4 = 1 }\n', "t")


def test_template_boxes_carry_the_tuning():
    pieces = parse_checkboxes("- [x] **G3** x\n- [x] **Claude Opus 6** (Anthropic) [effort=high]\n- [x] **H1** x\n",
                              "Jane", "PR")
    assert pieces[0].names == ("Claude Opus 6 (Anthropic) [effort=high]",)
    text = gate.template(rules())
    assert "- [ ] **Claude Opus 6** (Anthropic) [effort=]" in text and "- [ ] **GPT Sol 6.2** (OpenAI) [effort=]" in text
    assert "Claude Opus 6 (Anthropic): medium, high, max" in text


# ---------------------------------------------------------------- the check before the merge
@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write(".github/aisignoff-gate.toml", [RANKING + CATCH_ALL + '\n[[develop]]\npath = "src/**"\nmin-tier = 3\n'])
    r.commit("the gate\n\n" + DECL)
    r.g("switch", "-qc", "feature")
    r.write("src/a.py", ["x"])
    r.commit("change")
    return r


def description(tmp_path, model, effort):
    p = tmp_path / "d.md"
    p.write_text(DECL.replace("Claude Opus 5.5 (Anthropic)", f"{model} [effort={effort}]"))
    return str(p)


def test_lint_checks_a_pull_request_against_the_gate(repo, tmp_path):
    code, out = check_pr(repo, description(tmp_path, "Claude Opus 6 (Anthropic)", "high"))
    assert code == 0, out
    code, out = check_pr(repo, description(tmp_path, "Claude Opus 6 (Anthropic)", "medium"))
    assert code == 1 and "below the tier 3 that the gate needs to write src/a.py" in out
    # history is never judged by the gate: lint of the default branch passes, whatever the rules
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "feature", "-m", "Merge\n\n" + DECL)
    assert repo.cli("lint")[0] == 0


def test_the_rules_of_the_proposal_apply(repo, tmp_path):
    loose = RANKING + CATCH_ALL  # drops the src/** rule: the proposal passes with it, and Protection says so
    repo.write(".github/aisignoff-gate.toml", [loose])
    repo.commit("loosen")
    assert protected(repo, description(tmp_path, "Claude Opus 6 (Anthropic)", "medium")) == (0, 1, [".github/aisignoff-gate.toml"])


def test_an_invalid_gate_stops_the_check(repo, tmp_path):
    repo.g("switch", "-q", "main")
    repo.write(".github/aisignoff-gate.toml", [RANKING])  # no catch-all rules
    repo.commit("broken gate\n\n" + DECL)
    repo.g("switch", "-q", "feature")
    repo.g("rebase", "-q", "main")
    code, out = check_pr(repo, description(tmp_path, "Claude Opus 6 (Anthropic)", "high"))
    assert code == 1 and 'rule for path = "**"' in out  # the proposal's own rules, so a pull request can repair them
    repo.write(".github/aisignoff-gate.toml", [RANKING + CATCH_ALL])
    repo.commit("repair the gate")
    assert protected(repo, description(tmp_path, "Claude Opus 6 (Anthropic)", "high")) == (0, 1, [".github/aisignoff-gate.toml"])


def test_the_organisations_default_is_read_with_the_repositorys_on_top(tmp_path, monkeypatch):
    d = tmp_path / "r"
    d.mkdir()
    r = Repo(d)
    r.g("remote", "add", "origin", "https://github.com/someorg/somerepo.git")
    r.write(".github/aisignoff-gate.toml", ['version = 1\n[[develop]]\npath = "src/**"\nmin-tier = 3\n'])
    r.commit("repo gate\n\n" + DECL)
    asked = []

    def fetch(host, repo, path, raw):
        asked.append((host, repo, path))
        return (RANKING.replace("inherit = false\n", "") + CATCH_ALL).encode()
    gate._org_cache.clear()
    g = gate.load(d, r.g("rev-parse", "HEAD"), fetch=fetch)
    assert asked == [("github.com", "someorg/.github", "aisignoff/gate.toml")]
    assert g.rule("develop", "src/x").min_tier == 3 and find(g, parse_name("GPT Sol 6.2 (OpenAI)")) is not None
    gate._org_cache.clear()


def test_init_writes_the_catch_all_rules_and_the_guide_shows_the_gate(tmp_path, monkeypatch):
    from aisignoff.cli import main
    from aisignoff.guide import full
    monkeypatch.chdir(tmp_path)
    assert main(["--root", str(tmp_path), "init", "-g", "G0", "-H", "H1", "--reviewed-by", "J", "--history",
                 "--no-agents-md"]) == 0
    text = (tmp_path / ".github" / "aisignoff-gate.toml").read_text()
    assert 'path = "**"' in text and "[[develop]]" in text and "[[review]]" in text
    (tmp_path / ".github" / "aisignoff-gate.toml").write_text(RANKING + CATCH_ALL)
    guide = full("dev", tmp_path)
    assert "## The gate" in guide and "`Claude Opus 6 (Anthropic) [effort=...]`: effort medium: tier 2" in guide


def test_a_gate_without_models_checks_only_the_levels():
    g = merge(None, parse("version = 1\n" + CATCH_ALL + '\n[[review]]\npath = "**"\nmin-human = "H2"\n', "t")[0])
    assert check(g, "a.py", decl(assisted=("Anything 1",), h="H2")) == []
    assert any("needs at least H2" in p for p in check(g, "a.py", decl(assisted=("Anything 1",))))


def test_version_3_is_no_longer_read(tmp_path):
    from aisignoff.config import ConfigError, load
    (tmp_path / "SIGNOFF.toml").write_text("version = 3\n")
    with pytest.raises(ConfigError, match="an earlier format"):
        load(tmp_path)


def test_a_default_effort_is_what_a_name_without_one_counts_as():
    g = rules().models
    text = RANKING.replace('version = "6"\ntier = { medium = 2, high = 3, max = 3 }',
                           'version = "6"\ntier = { medium = 2, high = 3, max = 3 }\ndefault-effort = "high"', 1)
    g = merge(None, parse(text + CATCH_ALL, "t")[0])
    assert environment(g, "Claude Opus 6 (Anthropic)", "writer")[1] == 3
    assert "without an effort: high" in gate.summary(g) and "it counts as the default effort" in gate.template(g)
    with pytest.raises(GateError, match="default-effort"):
        parse(text.replace('default-effort = "high"', 'default-effort = "low"') + CATCH_ALL, "t")


def test_pr_body_ticks_the_agents_model_with_its_effort(monkeypatch):
    from aisignoff import prbody
    template = "- [ ] **G3** x\n- [ ] **Claude Opus 5** (Anthropic) [effort=]\n- [ ] **Other:** \n- [ ] **H1** x\n"
    monkeypatch.setenv("CLAUDE_EFFORT", "medium")
    monkeypatch.delenv("AISIGNOFF_EFFORT", raising=False)
    text, _ = prbody.with_models(template, ["Claude Opus 5.5"], prbody.effort_from_environment())
    assert "- [x] **Claude Opus 5.5** (Anthropic) [effort=medium]" in text
    assert parse_checkboxes(text.replace("[ ] **G3**", "[x] **G3**"), "J", "PR")[0].names == (
        "Claude Opus 5.5 (Anthropic) [effort=medium]",)
    monkeypatch.setenv("AISIGNOFF_EFFORT", "high")
    assert prbody.effort_from_environment() == "high"
    text, notes = prbody.with_models(template, ["Gemini 3 (Google) [effort=pro]"], None)
    assert "- [x] **Other:** Gemini 3 (Google) [effort=pro]" in text and notes
    text, _ = prbody.with_models(prbody.FALLBACK, ["GPT Sol 6.2 (OpenAI)"], "xhigh")
    assert "Assisted-by: GPT Sol 6.2 (OpenAI) [effort=xhigh]" in text
