"""The smaller decisions on GPT Astra's review of 0.45.1 (0.46.0):

- the base branch's gate rules are loaded for every pull request into a branch with [history]: rules that can't be
  used stop the check (exit code 2) also for a change that only adds a report, and for a permitted change of protected
  settings; a permitted gate change whose file requires an organisation's default that isn't found fails (exit 1);
- the word checks ("a self-check is A0", "A2 and A3 need a different model") judge what the change declares, not a
  review the record combines from elsewhere, with and without a ranking;
- a SIGNOFF.toml of an earlier commit that can't be read, where history needs the review folder of that time, stops
  the command (exit code 2) and names the commit and the file;
- diff --json gives a "self" entry's attested object commit = "self" next to path and blob."""
import json

import pytest

from test_reviews_0331 import D0, TOML, desc, repo  # noqa: F401

CATCH_ALL = 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n'
SOL = "AI-Generation: G3\nAssisted-by: GPT Sol 6 (OpenAI)\nHuman-Review: H1\nReviewed-by: Jane\n"


def gated(repo, text):
    repo.write(".github/aisignoff-gate.toml", [text])
    repo.commit("gate\n\n" + D0)


# ---------------------------------------------------------------- the base's rules, for every pull request
@pytest.mark.parametrize("kind", ["a report alone", "history turned off"])
def test_unusable_base_rules_stop_every_pull_request(repo, tmp_path, kind):
    gated(repo, "version = 1\n")  # no catch-all rules: can't be used
    repo.g("switch", "-qc", "pr")
    if kind == "a report alone":
        repo.write("reviews/report.md", ["findings"])
    else:
        (repo.d / "SIGNOFF.toml").write_text(TOML.replace("[history]\nenabled = true\n", "") + 'AI-Review = "A0"\n')
    repo.commit("the change")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 2 and 'has no [[develop]] rule for path = "**"' in out, out


def test_a_permitted_gate_file_that_requires_a_missing_default_fails(repo, tmp_path):
    gated(repo, CATCH_ALL)
    repo.g("switch", "-qc", "pr")
    repo.write(".github/aisignoff-gate.toml", [CATCH_ALL.replace("inherit = false", 'inherit = "required"')])
    repo.commit("require the default")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 1 and "can't be used as the gate's rules" in out and "inherit = \"required\"" in out, out


# ---------------------------------------------------------------- the word checks judge the change's declaration
@pytest.mark.parametrize("ranking", [False, True])
def test_an_old_review_by_the_writer_doesnt_veto_restored_content(repo, tmp_path, ranking):
    # GPT Astra's restore.py: GPT Sol reviewed f at A2; a change by GPT Sol restores that content
    gated(repo, CATCH_ALL + ('[[model]]\nname = "GPT Sol"\ntier = 1\n' if ranking else ""))
    repo.write("f", ["original"])
    repo.commit("f\n\n" + D0)
    repo.write("reviews/report.md", ["report"])
    code, out = repo.cli("attest", "f", "-a", "A2", "--ai-reviewed-by", "GPT Sol 6 (OpenAI)", "--report", "reviews/report.md",
                         "--findings", "none", "--to", "reviews/r.toml")
    assert code == 0, out
    repo.commit("the review\n\n" + D0)
    repo.write("f", ["other"])
    repo.commit("other\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("f", ["original"])
    repo.commit("restore")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, SOL), "--base", "main")
    assert code == 0 and "review by a different model" not in out, out


def test_the_changes_own_review_by_its_writer_still_fails(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("f", ["new"])
    repo.commit("f")
    repo.write("reviews/report.md", ["report"])
    code, out = repo.cli("attest", "--self", "-a", "A2", "--ai-reviewed-by", "GPT Sol 6 (OpenAI)", "--report", "reviews/report.md",
                         "--findings", "none", "--to", "reviews/r.toml")
    assert code == 0, out
    repo.commit("its review")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, SOL), "--base", "main")
    assert code == 1 and "A2 is a review by a different model" in out, out


# ---------------------------------------------------------------- an earlier configuration that can't be read
def test_an_unreadable_earlier_signoff_toml_stops_the_command(repo):
    repo.write("reviews/r.toml", ["version = 1", "[[attestations]]", f'commit = "{repo.sha}"', 'AI-Review = "A1"',
                                  'AI-Reviewed-by = "GPT Sol 6 (OpenAI), new session"', 'AI-Review-Findings = "major"'])
    repo.commit("a review\n\n" + D0)
    (repo.d / "SIGNOFF.toml").write_text(TOML + "[review\n")
    broken = repo.commit("a broken SIGNOFF.toml, committed directly\n\n" + D0)
    repo.g("mv", "reviews", "checks")
    (repo.d / "SIGNOFF.toml").write_text(TOML + '[review]\ndir = "checks"\n')
    repo.commit("repaired, and the folder moved\n\n" + D0)
    code, out = repo.cli("report", "--json")
    assert code == 2 and f"SIGNOFF.toml of commit {broken} can't be read" in out, out


# ---------------------------------------------------------------- diff --json
def test_diff_json_names_a_self_entry_as_self(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("a.py", ["a", "b"])
    repo.commit("b")
    code, out = repo.cli("attest", "--self", "-a", "A1", "--ai-reviewed-by", "GPT Sol 6 (OpenAI), new session",
                         "--findings", "none", "--to", "reviews/r.toml")
    assert code == 0, out
    repo.commit("its review")
    code, out = repo.cli("diff", "main", "--json", "--declare-from", desc(tmp_path))
    assert code == 0, out
    [item] = json.loads(out)["attested"]
    blob = repo.g("rev-parse", "HEAD:a.py")
    assert (item["commit"], item["path"], item["blob"]) == ("self", "a.py", blob), item
