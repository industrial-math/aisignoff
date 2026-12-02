"""The findings of the independent review of the whole codebase at 0.28.4: init's catch-all rules replacing the
organisation's default, SIGNOFF.toml entries copied or reordered past the checks, an attestation of a path renamed
away that no pull request could clear (tests in test_review_0283 and test_history_precedence), an Assisted-by value
that lists several models, and a moved review folder changing the order of the reviews."""
import json

import pytest

from aisignoff import gate
from aisignoff.gate import GateError, check, merge, parse
from test_gate import CATCH_ALL, RANKING, decl, rules  # noqa: F401
from test_review_018 import HIST, Repo, no_ci  # noqa: F401

G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Dev\nAI-Review: A0\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    return Repo(d)


def text(tmp_path, body):
    p = tmp_path / "d.md"
    p.write_text(body)
    return str(p)


# ---------------------------------------------------------------- 1. init and the organisation's default
ORG = RANKING + CATCH_ALL + '\n[[review]]\npath = "src/**"\nmin-human = "H2"\n'


def test_init_writes_the_catch_all_rules_only_without_an_organisations_default(tmp_path, monkeypatch):
    monkeypatch.setattr(gate, "_org_default", lambda root, fetch=None: None)
    assert gate.init_text(tmp_path) == (gate.INIT_TEXT, None)
    monkeypatch.setattr(gate, "_org_default", lambda root, fetch=None: ORG)
    written, note = gate.init_text(tmp_path)
    assert "organisation's default gate applies" in note
    repo_rules, inherit = parse(written, "repo")
    assert inherit is True and not repo_rules.develop and not repo_rules.review
    merged = merge(parse(ORG, "org")[0], repo_rules)
    assert any("needs at least H2" in p for p in check(merged, "src/a.py", decl(h="H1")))  # the default's rule holds


def test_init_comments_the_rules_out_when_the_default_cant_be_read(tmp_path, monkeypatch):
    def unreadable(root, fetch=None):
        raise GateError("offline")
    monkeypatch.setattr(gate, "_org_default", unreadable)
    written, note = gate.init_text(tmp_path)
    assert "couldn't be read" in note and "\n# [[develop]]" in written and "\n[[develop]]" not in written


# ---------------------------------------------------------------- 2. SIGNOFF.toml entries copied or reordered
def corrections(sha, *entries):
    return "".join(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "{h}"\nReviewed-by = ["{who}"]\n'
                   for h, who in entries)


@pytest.fixture
def corrected(repo):
    repo.write("a.py", ["x"])
    sha = repo.commit("code\n\n" + G0)
    (repo.d / "SIGNOFF.toml").write_text(HIST + corrections(sha, ("H1", "Dev"), ("H3", "Alice")))
    repo.commit("corrections\n\n" + G0)
    repo.write(".github/aisignoff-gate.toml", ['version = 1\ninherit = false\n' + CATCH_ALL
                                               + '\n[[review]]\npath = "**"\nmin-human = "H2"\n'])
    repo.commit("the gate\n\nAI-Generation: G0\nHuman-Review: H2\nReviewed-by: Dev\nAI-Review: A0\n")
    repo.g("switch", "-qc", "pr")
    return repo, sha


DESC = "AI-Generation: G0\nHuman-Review: H2\nReviewed-by: Dev\nAI-Review: A0\n"


def test_a_copy_of_an_older_entry_is_a_new_entry(corrected, tmp_path):
    repo, sha = corrected
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(corrections(sha, ("H1", "Dev")))  # byte for byte the first entry: as the last one it would count
    repo.commit("copy")
    code, out = repo.cli("lint", "--declare-from", text(tmp_path, DESC), "--base", "main")
    assert code == 1 and "[[commits]] entry 3" in out and "needs at least H2" in out


def test_reordering_entries_is_removing_and_adding_them(corrected, tmp_path):
    repo, sha = corrected
    (repo.d / "SIGNOFF.toml").write_text(HIST + corrections(sha, ("H3", "Alice"), ("H1", "Dev")))
    repo.commit("swap")
    code, out = repo.cli("lint", "--declare-from", text(tmp_path, DESC), "--base", "main")
    assert code == 1 and "removes SIGNOFF.toml [[commits]] entry 1" in out


def test_gc_may_remove_an_entry_between_others(corrected, tmp_path):
    from aisignoff.history import match_in_order

    class E:
        def __init__(self, c):
            self.commit, self.values = c, {}
    a, b, c = E("a"), E("b"), E("c")
    assert match_in_order([a, b, c], [a, c]) == ([True, True], [b])
    assert match_in_order([a, b], [b, a]) == ([True, False], [a])


# ---------------------------------------------------------------- 4. an Assisted-by value with several models
SONNET = '\n[[model]]\nname = "Claude Sonnet"\nvendor = "Anthropic"\nversion = "7"\ntier = 1\n'


def test_every_model_of_an_assisted_by_value_is_a_writer():
    g = rules(SONNET + '\n[[develop]]\npath = "**"\nmin-tier = 3\n')
    both = decl(assisted=("Claude Opus 6 (Anthropic) [effort=high], Claude Sonnet 7 (Anthropic)",), a="A2",
                reviewers=("Claude Sonnet 7 (Anthropic), reviews/r.md",))
    problems = check(g, "a.py", both)
    assert any("'Claude Sonnet 7 (Anthropic)' is tier 1" in p for p in problems)
    assert any("names only models that wrote it" in p for p in problems)


def test_a_writer_the_ranking_doesnt_know_is_compared_by_its_words():
    d = decl(assisted=("claude-opus-6",), a="A2", reviewers=("Claude Opus 6 (Anthropic) [effort=high], reviews/r.md",))
    assert any("names only models that wrote it" in p for p in check(rules(), None, d, "review"))


# ---------------------------------------------------------------- 5. moving the review folder
RECORD = ('[[attestations]]\ncommit = "{sha}"\nAI-Review = "A2"\nAI-Reviewed-by = ["{who}, reviews/{n}.md"]\n'
          'AI-Review-Findings = "{f}"\n')


def test_moving_the_review_folder_keeps_the_order_of_the_reviews(repo):
    repo.write("a.py", ["x"])
    sha = repo.commit("code\n\n" + G0)
    repo.write("reviews/r1.md", ["one"])
    repo.write("reviews/2026-12-01-b.toml", [RECORD.format(sha=sha, who="GPT Sol 6.2 (OpenAI) [effort=high]",
                                                           n="r1", f="none")])
    repo.commit("review 1")
    repo.write("reviews/r2.md", ["two"])
    repo.write("reviews/2026-12-01-a.toml", [RECORD.format(sha=sha, who="Gemini 3 Pro (Google)", n="r2",
                                                           f="critical")])
    repo.commit("review 2")  # sorts first by name, but was recorded later: its findings count

    def findings():
        code, out = repo.cli("report", "--json")
        return {f["path"]: f for f in json.loads(out)["files"]}["a.py"].get("Findings")
    assert findings() == "F3"
    repo.g("mv", "reviews", "audits")
    (repo.d / "SIGNOFF.toml").write_text(HIST.replace("[history]", '[review]\ndir = "audits"\n\n[history]'))
    repo.commit("move the review folder\n\n" + G0)
    assert findings() == "F3"
