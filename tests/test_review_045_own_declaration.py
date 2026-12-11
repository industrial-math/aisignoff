"""The gate judges what the change itself declares (0.45.0, GPT Astra's first and fifth finding of the review of 0.44.0).
For a line a change lands, the gate's rules judge the description's generation and human review, and the AI review of
the change's own "self" entries that cover the line (A0 without one). A review recorded earlier for the same content,
or a person's attestation in SIGNOFF.toml, counts in the record after the merge, not at the gate. A file under
precedence = "override" is judged for generation and human review only."""
import json

from test_reviews_0331 import D0, desc, repo  # noqa: F401

GATE = '''version = 1
inherit = false
[[model]]
name = "GPT Sol"
vendor = "OpenAI"
version = "6"
tier = 1
[[model]]
name = "Reviewer"
tier = 3
[[develop]]
path = "**"
[[review]]
path = "**"
min-human = "H2"
min-ai = "A1"
'''
H0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\n"
H2 = "AI-Generation: G0\nHuman-Review: H2\nReviewed-by: Jane\n"
REVIEW = ["-a", "A1", "--findings", "major", "--ai-reviewed-by", "Reviewer, new session"]


def check(repo, tmp_path, text, *extra):
    return repo.cli("lint", "--declare-from", desc(tmp_path, text), "--base", "main", *extra)


def reviewed_then_replaced(repo):
    """f.txt reviewed (A1 in a record file, H2 by a person in SIGNOFF.toml), then replaced on main; a branch "restore"
    off main."""
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.write("f.txt", ["original"])
    repo.commit("setup\n\n" + D0)
    assert repo.cli("attest", "f.txt", *REVIEW, "--to", "reviews/r.toml")[0] == 0
    assert repo.cli("attest", "f.txt", "-H", "H2", "--reviewed-by", "Pat")[0] == 0
    repo.commit("reviewed\n\n" + D0)
    repo.write("f.txt", ["replacement"])
    repo.commit("replacement\n\n" + D0)
    repo.g("switch", "-qc", "restore")


def test_restored_content_meets_no_minimum_with_old_reviews(repo, tmp_path):
    # Astra's gate_reviews.sh: before 0.45.0 the restored bytes passed with H0 and no review of the change
    reviewed_then_replaced(repo)
    repo.write("f.txt", ["original"])
    repo.commit("restore")
    code, out = check(repo, tmp_path, H0)
    assert code == 1 and "the gate needs at least H2 for f.txt (declared H0" in out \
        and "the gate needs at least A1 for f.txt (declared A0" in out, out


def test_the_record_still_combines_them_after_the_merge(repo, tmp_path):
    reviewed_then_replaced(repo)
    repo.write("f.txt", ["original"])
    repo.commit("restore")
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "restore", "-m", "land\n\n" + H0)
    code, out = repo.cli("report", "--json")
    f = next(x for x in json.loads(out)["files"] if x["path"] == "f.txt")
    assert [(p["Human-Review"], p["AI-Review"], p["Findings"]) for p in f["parts"]] == [("H2", "A1", "F2")], out


def test_the_change_declares_what_the_gate_asks(repo, tmp_path):
    reviewed_then_replaced(repo)
    repo.write("f.txt", ["original"])
    repo.commit("restore")
    assert repo.cli("attest", "--self", *REVIEW, "--to", "reviews/self.toml")[0] == 0
    repo.commit("review")
    code, out = check(repo, tmp_path, H2)
    assert code == 0, out


OVERRIDE = '''
[[annotations]]
path = "generated.txt"
precedence = "override"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Jane"
'''
TIERED = GATE.replace('min-human = "H2"\n', "") + '''[[review]]
path = "generated.txt"
min-ai = "A1"
min-tier = 3
'''


def test_an_override_isnt_judged_with_another_files_reviewer(repo, tmp_path):
    # Astra's override.sh: each file alone passed, together the override file borrowed the tier-1 reviewer of source
    (repo.d / "SIGNOFF.toml").write_text((repo.d / "SIGNOFF.toml").read_text() + OVERRIDE)
    repo.write(".github/aisignoff-gate.toml", [TIERED])
    repo.write("generated.txt", ["before"])
    repo.write("source", ["one"])
    repo.commit("init\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("generated.txt", ["after"])
    repo.write("source", ["two"])
    repo.commit("both")
    code, out = repo.cli("attest", "--self", "-a", "A1", "--findings", "minor", "--ai-reviewed-by",
                         "GPT Sol 6 (OpenAI), new session", "--to", "reviews/one.toml")
    assert code == 0 and "Left out generated.txt" in out, out
    repo.commit("review")
    code, out = check(repo, tmp_path, H0)
    assert code == 0 and "generated.txt" not in out, out


def test_an_override_is_still_judged_for_generation_and_human_review(repo, tmp_path):
    (repo.d / "SIGNOFF.toml").write_text((repo.d / "SIGNOFF.toml").read_text() + OVERRIDE)
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.write("generated.txt", ["before"])
    repo.commit("init\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("generated.txt", ["after"])
    repo.commit("regenerate")
    code, out = check(repo, tmp_path, H0)
    assert code == 1 and "generated.txt: the gate needs at least H2" in out and "A1" not in out, out
