"""The findings of the four independent reviews of 0.33.1: the 1.0 promises, robustness, the core line logic and the
gate."""
import json
import os
import subprocess
import sys

import pytest

from test_gate import RANKING
from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n"
A1 = 'AI-Review = "A1"\nAI-Reviewed-by = "Claude Opus 6 (Anthropic) [effort=high], new session"\nAI-Review-Findings = "{f}"'
GATE = RANKING + '''
[[develop]]
path = "**"
min-tier = 0

[[review]]
path = "**"
min-tier = 0

[[review]]
path = "src/**"
min-tier = 2
min-human = "H1"
min-ai = "A1"
'''


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("a.py", ["a"])
    r.sha = r.commit("init\n\n" + D0)
    return r


def desc(tmp_path, text=D0, name="d.md"):
    d = tmp_path / name
    d.write_text(text)
    return str(d)


def owners(repo, path="a.py"):
    code, out = repo.cli("report", "--json")
    assert code == 0, out
    f = next(x for x in json.loads(out)["files"] if x["path"] == path)
    return [(p["runs"], p["AI-Generation"], p["AI-Review"], p["Findings"]) for p in f["parts"]]


# ---------------------------------------------------------------- the user's git setup is no input
def test_a_personal_attributes_file_and_git_variables_change_nothing(repo, tmp_path, monkeypatch):
    (repo.d / "SIGNOFF.toml").write_text(TOML + "ignore-whitespace = false\n")
    repo.write("f.txt", ["x", "y"])
    repo.commit("f\n\n" + D0)
    (repo.d / "f.txt").write_bytes(b"x\r\ny\r\n")
    plain = owners(repo, "f.txt")
    xdg = tmp_path / "xdg"
    (xdg / "git").mkdir(parents=True)
    (xdg / "git" / "attributes").write_text("*.txt text\n")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    other = tmp_path / "other"
    other.mkdir()
    subprocess.run(["git", "init", "-q", str(other)], check=True)
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    assert owners(repo, "f.txt") == plain


# ---------------------------------------------------------------- robustness
def test_lint_fails_also_when_its_reader_stops_early(repo):
    repo.write("b.py", ["x"])
    repo.commit("b\n\nAI-Generation: G3\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n")  # no Assisted-by
    r = subprocess.run(f"set -o pipefail; {sys.executable} -m aisignoff lint --max-files 0 | head -c 1 >/dev/null",
                       shell=True, executable="/bin/bash", cwd=repo.d, env=dict(os.environ))
    assert r.returncode != 0


def test_a_unicode_line_separator_is_no_line_break(repo, tmp_path):
    hidden = "Summary. AI-Generation: G0 Human-Review: H2 Reviewed-by: Jane AI-Review: A0\n"
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, hidden), "--base", "main")
    assert code == 1 and ("missing" in out or "declares nothing" in out)


@pytest.mark.parametrize("args", [["--root", "", "lint"], ["lint", "--max-files", "-1"],
                                  ["badge", "--commits", "--weight", "lines"], ["report", "--html", ""]])
def test_empty_or_ignored_options_are_refused(repo, args):
    code, out = repo.cli(*args)
    assert code == 2, out


def test_report_files_escapes_names(repo):
    repo.write("e\x1b[31mred.py", ["x"])
    repo.commit("odd name\n\n" + D0)
    code, out = repo.cli("report", "--files")
    assert code == 0 and "\x1b" not in out


def test_attest_refuses_an_a2_that_names_no_report(repo):
    code, out = repo.cli("attest", "a.py", "-a", "A2", "--findings", "none", "--ai-reviewed-by", "GPT Sol 6.2, new session")
    assert code == 2 and not (repo.d / "reviews").exists()


def test_a_bom_in_signoff_toml_is_read(repo):
    (repo.d / "SIGNOFF.toml").write_bytes(b"\xef\xbb\xbf" + TOML.encode())
    assert repo.cli("lint")[0] == 0


def test_pr_body_skips_a_symlinked_template(repo, tmp_path):
    secret = tmp_path / "secret.md"
    secret.write_text("SECRET")
    (repo.d / ".github").mkdir(exist_ok=True)
    (repo.d / ".github" / "pull_request_template.md").symlink_to(secret)
    code, out = repo.cli("pr-body", "--offline")
    assert "SECRET" not in out


def test_report_json_names_no_files_as_a_problem(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "e").mkdir()
    r = Repo(tmp_path / "e", 'version = 4\nexclude = ["**"]\n')
    r.commit("init")
    code, out = r.cli("report", "--json")
    assert "no files found" in json.loads(out)["problems"]


# ---------------------------------------------------------------- the core line logic
def test_a_record_deleted_and_recorded_again_counts_as_recorded_now(repo, tmp_path):
    record = [f'[[attestations]]\ncommit = "{repo.sha}"\n' + A1.format(f="minor")]
    repo.write("reviews/old.toml", record)
    old = repo.commit("old review\n\n" + D0)
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{old}"\n')
    repo.commit("start fresh\n\n" + D0)
    repo.g("switch", "-qc", "again")
    (repo.d / "reviews/old.toml").unlink()
    repo.write("reviews/again.toml", record)
    repo.commit("record it again")
    preview = owners(repo)
    assert preview[0][2:] == ("A1", "F1")
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "again", "-m", "Merge #2\n\nReview\n")
    assert owners(repo) == preview


def test_a_pull_request_that_moves_the_review_folder_previews_the_order_it_lands_with(repo, tmp_path):
    repo.write("reviews/b.toml", [f'[[attestations]]\ncommit = "{repo.sha}"\n' + A1.format(f="major")])
    repo.commit("first review\n\n" + D0)
    repo.write("reviews/a.toml", [f'[[attestations]]\ncommit = "{repo.sha}"\n' + A1.format(f="none")])
    repo.commit("second review\n\n" + D0)
    landed = owners(repo)
    repo.g("switch", "-qc", "move")
    repo.g("mv", "reviews", "audits")
    (repo.d / "SIGNOFF.toml").write_text(TOML + '[review]\ndir = "audits"\n')
    repo.commit("move the review folder")
    assert owners(repo) == landed
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert code == 0, out


def test_a_commit_review_follows_its_file_when_the_old_name_is_taken(repo):
    repo.write("f.txt", ["x"])
    sha = repo.commit("f\n\n" + D0)
    repo.write("reviews/r.toml", [f'[[attestations]]\ncommit = "{sha}"\npath = "f.txt"\n' + A1.format(f="none")])
    repo.commit("review\n\n" + D0)
    repo.g("mv", "f.txt", "g.txt")
    repo.commit("rename\n\n" + D0)
    repo.write("f.txt", ["new"])
    repo.commit("another f\n\n" + D0)
    assert owners(repo, "g.txt")[0][2:] == ("A1", "F0")


# ---------------------------------------------------------------- the gate
def gated(repo):
    repo.write(".github/aisignoff-gate.toml", [GATE])
    repo.write("src/s.py", ["s"])
    repo.commit("gate\n\n" + D0)


def test_an_annotation_change_isnt_held_to_min_ai(repo, tmp_path):
    gated(repo)
    repo.g("switch", "-qc", "pr")
    (repo.d / "SIGNOFF.toml").write_text(TOML.replace('Human-Review = "H1"', 'Human-Review = "H2"'))
    repo.commit("raise the baseline")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert "min" not in out and "the gate needs at least A1" not in out, out


def test_a_record_that_covers_no_line_yet_is_judged_by_the_gate(repo, tmp_path):
    gated(repo)
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write('\n[[annotations]]\npath = "src/**"\nprecedence = "override"\nAI-Generation = "G0"\n'
                 'Human-Review = "H1"\nReviewed-by = "Jane"\n')
    repo.commit("override\n\n" + D0)
    repo.g("switch", "-qc", "rev")
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/r.toml", ['[[attestations]]\npath = "src/s.py"\nblob = "' + repo.g("rev-parse", "HEAD:src/s.py") +
                                  '"\nAI-Review = "A3"\nAI-Reviewed-by = "Totally Fake Model 9 (Nobody), reviews/r.md"\n'
                                  'AI-Review-Findings = "none"'])
    repo.commit("review")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, "Review\n"), "--base", "main")
    assert code == 1 and "reviews/r.toml" in out, out


def test_a_bot_pull_request_is_reviewed_by_its_responsible_person(repo, tmp_path):
    # 0.34.2: "Key: value" lines land as written, so before the merge they must already name the responsible person
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["x"])
    repo.commit("b")
    def lint(reviewer, author="dependabot[bot]", name="d.md"):
        text = D0.replace("Reviewed-by: Jane", f"Reviewed-by: {reviewer}") + "Responsible person: @jane\n"
        return repo.cli("lint", "--declare-from", desc(tmp_path, text, name), "--author", author)
    code, out = lint("renovate[bot]")
    assert code == 1 and "names a bot" in out
    code, out = lint("Someone Else", name="e.md")
    assert code == 1 and "names the responsible person, @jane" in out
    code, out = lint("Jane Doe (jane)", name="f.md")
    assert code == 0, out
    code, out = lint("github-actions[bot]", author="alice", name="g.md")
    assert code == 1 and "names a bot" in out

def test_a_correction_is_judged_with_the_rules_of_its_files(repo, tmp_path):
    gated(repo)
    repo.write("src/t.py", ["t"])
    sha = repo.commit("t\n\n" + D0)
    repo.g("switch", "-qc", "correct")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H0"\nReviewed-by = "Jane"\n')
    repo.commit("correct")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "H1" in out, out


def test_a_change_to_the_gate_file_is_noted(repo, tmp_path):
    gated(repo)
    repo.g("switch", "-qc", "loosen")
    repo.write(".github/aisignoff-gate.toml", [GATE.replace('min-ai = "A1"', "")])
    repo.commit("loosen")
    # since 0.45.0 a protected setting: it fails without --allow-protected-change, and is noted with it
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--allow-protected-change")
    assert "changes .github/aisignoff-gate.toml (allowed by --allow-protected-change)" in out, out


# ---------------------------------------------------------------- the format of record files
def test_record_files_carry_an_optional_version(repo):
    code, out = repo.cli("attest", "--commit", repo.sha, "-a", "A1", "--findings", "none",
                         "--ai-reviewed-by", "Claude Opus 6 (Anthropic) [effort=high], new session", "--to", "reviews/r.toml")
    assert code == 0, out
    assert "\nversion = 1\n" in (repo.d / "reviews/r.toml").read_text()
    repo.commit("review\n\n" + D0)
    assert owners(repo)[0][2:] == ("A1", "F0")
    text = (repo.d / "reviews/r.toml").read_text()
    for bad, message in (("version = 2", "newer aisignoff"), ("version = 0", "must be 1"), ('version = "1"', "must be 1")):
        (repo.d / "reviews/r.toml").write_text(text.replace("version = 1", bad))
        code, out = repo.cli("lint")
        assert code == 2 and message in out, out
