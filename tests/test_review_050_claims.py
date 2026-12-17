"""The gate checks claims individually and uses the target's rules throughout."""

from test_review_038_gate_file import landed_broken
from test_review_044_gate_leaves import org  # noqa: F401
from test_reviews_0331 import D0, GATE, TOML, desc, repo  # noqa: F401

BODY = "AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic) [effort=high]\nHuman-Review: H1\nReviewed-by: Jane\n"
GATE_FILE = ".github/aisignoff-gate.toml"


def check(repo, tmp_path, *args, body=D0):
    return repo.cli("lint", "--declare-from", desc(tmp_path, body), "--base", "main", *args)


def self_entry(repo, level, reviewer, report=None):
    blob = repo.g("rev-parse", "HEAD:a.py")
    return ("[[attestations]]\n"
            f'commit = "self"\npath = "a.py"\nblob = "{blob}"\nAI-Review = "{level}"\n'
            f'AI-Reviewed-by = "{reviewer}"\nAI-Review-Findings = "none"\n'
            + (f'AI-Review-Report = "{report}"\n' if report else ""))


def test_a_whitespace_only_self_entry_still_names_an_independent_reviewer(repo, tmp_path):
    repo.write("a.py", ["one word"])
    repo.commit("base\n\n" + D0)
    repo.g("switch", "-qc", "topic")
    repo.write("a.py", ["one  word"])
    repo.commit("whitespace only")
    repo.write("reviews/r.toml", [self_entry(repo, "A2", "Claude Opus 6 (Anthropic)", "https://example.com/report")])
    repo.commit("new entry even though blame preserves the line")
    code, out = check(repo, tmp_path, body=BODY)
    assert code == 1 and "names only models that wrote it" in out, out


def test_a_review_that_loses_the_level_comparison_still_needs_a_ranked_model(repo, tmp_path):
    repo.write(GATE_FILE, [GATE])
    repo.commit("gate\n\n" + D0)
    repo.g("switch", "-qc", "topic")
    repo.write("a.py", ["edited"])
    repo.commit("edit")
    strong = self_entry(repo, "A2", "GPT Sol 6.2 (OpenAI) [effort=high]", "https://example.com/report")
    weak = self_entry(repo, "A1", "Unranked Model")
    repo.write("reviews/r.toml", [strong + weak])
    repo.commit("two entries")
    code, out = check(repo, tmp_path)
    assert code == 1 and "entry 2" in out and "Unranked Model" in out, out
    assert "entry 1" not in out, out


def test_human_attestation_has_hard_rules_but_no_path_minimum(repo, tmp_path):
    repo.write(GATE_FILE, [GATE])
    repo.write("src/f", ["code"])
    sha = repo.commit("base\n\n" + D0)
    repo.g("switch", "-qc", "topic")
    entry = f'[[attestations]]\ncommit = "{sha}"\npath = "src/f"\nHuman-Review = "H0"\n'
    repo.write("SIGNOFF.toml", [TOML + entry])
    repo.commit("attestation missing name")
    code, out = check(repo, tmp_path)
    assert code == 1 and "[[attestations]] entry 1: Human-Review needs Reviewed-by" in out, out
    repo.write("SIGNOFF.toml", [TOML + entry + 'Reviewed-by = "Jane"\n'])
    repo.commit("name human")
    code, out = check(repo, tmp_path)
    assert code == 0, out


def test_each_correction_is_judged_even_when_another_sets_the_same_axis(repo, tmp_path):
    repo.write(GATE_FILE, [GATE])
    repo.write("a.py", ["new"])
    sha = repo.commit("base\n\n" + D0)
    repo.g("switch", "-qc", "topic")
    entry = f'[[commits]]\ncommit = "{sha}"\nAI-Generation = '
    repo.write("SIGNOFF.toml", [TOML + entry + '"G3"\nAssisted-by = "Unranked Model"\n' + entry + '"G0"\n'])
    repo.commit("two corrections")
    code, out = check(repo, tmp_path)
    assert code == 1 and "[[commits]] entry 1" in out and "Unranked Model" in out, out
    assert "[[commits]] entry 2" not in out, out


def test_an_unusable_target_gate_takes_precedence_over_a_stale_topic(repo, tmp_path):
    repo.g("switch", "-qc", "topic")
    repo.write("topic", ["topic"])
    repo.commit("topic")
    repo.g("switch", "-q", "main")
    landed_broken(repo)
    repo.g("switch", "-q", "topic")
    code, out = check(repo, tmp_path)
    assert code == 2 and "default branch" in out and "reviw" in out, out


def test_missing_default_required_only_by_a_permitted_gate_edit_is_exit_one(repo, org, tmp_path):
    repo.write(GATE_FILE, [GATE])
    repo.commit("local gate\n\n" + D0)
    repo.g("switch", "-qc", "topic")
    repo.write(GATE_FILE, [GATE.replace("inherit = false", 'inherit = "required"')])
    repo.commit("require default")
    code, out = check(repo, tmp_path, "--allow-protected-change")
    assert code == 1 and "can't be found" in out, out



def test_untracked_alias_is_no_committed_report(repo, tmp_path):
    repo.g("switch", "-qc", "topic")
    repo.write("a.py", ["edited"])
    repo.commit("edit")
    repo.write("reviews/real.md", ["review"])
    (repo.d / "reviews" / "alias.md").symlink_to("real.md")
    repo.write("reviews/r.toml", [self_entry(repo, "A2", "Reviewer", "reviews/alias.md")])
    repo.g("add", "reviews/real.md", "reviews/r.toml")
    repo.g("commit", "-qm", "add evidence and record")
    code, out = check(repo, tmp_path)
    assert code == 1 and "the review report" in out, out


def test_a_missing_target_gate_blob_is_a_required_input_error(repo, tmp_path):
    repo.write(GATE_FILE, [GATE])
    repo.commit("gate\n\n" + D0)
    blob = repo.g("rev-parse", f"HEAD:{GATE_FILE}")
    repo.g("switch", "-qc", "topic")
    repo.write("a.py", ["change"])
    repo.commit("edit")
    (repo.d / ".git" / "objects" / blob[:2] / blob[2:]).unlink()
    code, out = check(repo, tmp_path)
    assert code == 2 and "git show failed" in out, out
