"""The findings of the 1.0 readiness review of 0.25.2 (reviews/2026-11-30-v0.25.2-1.0-opus.md): the order of
the owner's review, units inside a merge, bot authors of landed commits, model names with a provider, key lines
next to an unticked template, writing commands with text that isn't UTF-8, symbolic links in the review folder,
history that isn't UTF-8, and the smaller ones."""
import json
import os
import subprocess
import sys

import pytest

from aisignoff.history import findings_line, parse_checkboxes
from aisignoff.model import _model_words, _same_model, findings_level_of, mentions_self_check
from aisignoff.project import Project
from test_review_018 import DECL, Repo, no_ci  # noqa: F401

A2_NONE = 'AI-Review = "A2"\nAI-Reviewed-by = "GPT Sol (OpenAI), https://example.org/r"\nAI-Review-Findings = "none"\n'


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    return Repo(d)


def levels(r, name):
    """'G H A F' of each line of a file."""
    res = {x.path: x for x in Project(r.d).results(quiet=True)}[name]
    out = {}
    for p in res.parts:
        d = p.declaration
        text = f"{d.generation} {d.human} {d.ai} {findings_level_of(d.findings) if d.ai in ('A1', 'A2', 'A3') else 'F-'}"
        for a, b in p.runs:
            for n in range(a, b + 1):
                out[n] = text
    return [out[n] for n in sorted(out)]


def run(r, *args, env=None, stdin=None):
    p = subprocess.run([sys.executable, "-m", "aisignoff", *args], cwd=r.d, capture_output=True,
                       env={**os.environ, **(env or {})}, input=stdin)
    return p.returncode, p.stdout, p.stderr.decode("utf-8", "replace")


# ---------------------------------------------------------------- 1. the order of the owner's review
def test_a_commits_entry_cant_record_an_ai_review(repo, tmp_path):
    """0.27.0: an AI review of A1-A3 goes into a record file; a [[commits]] entry that a change adds and that
    gives one fails the check before the merge (the one of 0.26.0 that restated a review is gone with it)."""
    repo.write("f.txt", ["a", "b"])
    c = repo.commit("add\n\n" + DECL)
    repo.g("switch", "-qc", "restate")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{c}"\nAI-Review = "A1"\n'
                 'AI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "major"\n')
    repo.commit("restate")
    code, out = repo.pr_check("restate", DECL, tmp_path)
    assert code == 2 and "never declares an AI review" in out  # 0.31: SIGNOFF.toml holds no AI review


def test_a_revert_to_reviewed_content_counts_after_the_earlier_review(repo):
    repo.write("f.txt", ["a", "b"])
    repo.commit("add\n\n" + DECL)
    blob = repo.g("rev-parse", "HEAD:f.txt")
    repo.write("reviews/r.toml", [f'[[attestations]]\npath = "f.txt"\nblob = "{blob}"\n{A2_NONE}'])
    repo.commit("record")
    repo.write("f.txt", ["a", "B"])
    repo.commit("edit\n\n" + DECL)
    repo.write("f.txt", ["a", "b"])
    # the revert's own review, recorded with it (0.37.0: a "self" record, never its message)
    repo.write("reviews/revert.toml", ['[[attestations]]\ncommit = "self"\nAI-Review = "A1"\nAI-Reviewed-by = '
                                       '"Claude Opus (Anthropic), new session"\nAI-Review-Findings = "critical"'])
    repo.commit("revert\n\nAI-Generation: G1\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Dev\n")
    assert levels(repo, "f.txt")[1] == "G1 H1 A2 F3"  # the critical finding isn't hidden by the older review


# ---------------------------------------------------------------- 2. a unit written inside a merge
def test_a_binary_file_takes_the_generation_of_the_merge(repo):
    """0.27.0: a unit, like a line, is declared by the commit that landed it, whatever a commit inside says."""
    repo.g("switch", "-qc", "feature")
    (repo.d / "fig.png").write_bytes(b"\x00\x01binary")
    repo.commit("figure\n\nAI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\n")
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "feature", "-m",
           "Merge pull request #1\n\n" + DECL.replace("G3", "G2"))
    assert levels(repo, "fig.png") == ["G2 H1 A0 F-"]


# ---------------------------------------------------------------- 3. a bot that opened a squashed pull request
BOXES = ("- [x] **G3** AI\n- [x] **Claude Opus** (Anthropic)\n- [x] **H1** tested\n"
         "- [x] **A1** Model: Claude Opus, new session\n\nAI-Review-Findings: none\n")


def bot_commit(repo, message):
    repo.write("f.txt", ["x"])
    repo.g("add", "-A")
    subprocess.run(["git", "-C", str(repo.d), "commit", "-q", "-m", message], check=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "dependabot[bot]", "GIT_AUTHOR_EMAIL": "bot@example.org"})


def test_a_landed_bot_commit_takes_the_responsible_person_as_reviewer(repo):
    bot_commit(repo, "Bump (#7)\n\n" + BOXES + "\nResponsible person: @jane\n")
    res = {x.path: x for x in Project(repo.d).results(quiet=True)}["f.txt"]
    assert res.parts[0].declaration.reviewed_by == ("jane",) and not res.parts[0].errors


def test_a_landed_bot_commit_without_a_responsible_person_keeps_its_author(repo):
    """0.27.0: a bot is recognised by its name, which is judged before the merge, never in history."""
    bot_commit(repo, "Bump (#7)\n\n" + BOXES)
    res = {x.path: x for x in Project(repo.d).results(quiet=True)}["f.txt"]
    assert res.parts[0].declaration.reviewed_by == ("dependabot[bot] <bot@example.org>",)
    assert not res.parts[0].errors


# ---------------------------------------------------------------- 4. model names
def test_a_provider_in_brackets_is_the_same_model():
    assert _same_model("Claude Opus 5.5 (Amazon Bedrock), https://x", ("Claude Opus 5.5 (Anthropic)",))
    assert _same_model("Claude Opus 5.5 (Google Vertex AI)", ("Claude Opus 5.5 (Anthropic)",))
    assert _same_model("Claude Opus 5.5 via AWS Bedrock", ("Claude Opus 5.5 (Anthropic)",))
    assert _model_words("Claude Code (Claude Opus 5.5)") == {"claude", "opus"}
    assert not _same_model("GPT Sol (OpenAI)", ("Claude Opus 5.5 (Anthropic)",))


def test_an_a2_reviewer_that_names_no_model_is_an_error(repo, tmp_path):
    repo.g("switch", "-qc", "feature")
    repo.write("f.txt", ["x"])
    repo.commit("x")
    # the change's review: its "self" record (0.37.0)
    repo.write("reviews/self.toml", ['[[attestations]]\ncommit = "self"\nAI-Review = "A2"\n'
                                     'AI-Reviewed-by = "Anthropic, https://example.org/r"\nAI-Review-Findings = "none"'])
    repo.commit("its review")  # 0.43.0: the check reads the record files of the commits
    desc = tmp_path / "d.md"
    desc.write_text(DECL)
    code, out = repo.cli("lint", "--declare-from", str(desc))
    assert code == 1 and "names no model" in out


# ---------------------------------------------------------------- 5. key lines next to an unticked template
def test_key_lines_next_to_an_unticked_template_declare(repo, tmp_path):
    repo.g("switch", "-qc", "feature")
    repo.write("f.txt", ["x"])
    repo.commit("x")
    desc = tmp_path / "d.md"
    desc.write_text("- [ ] **G3** AI\n- [ ] **H1** tested\n- [ ] **A0** none\n\n" + DECL)
    code, out = repo.cli("lint", "--declare-from", str(desc))
    assert "both as trailers" not in out and code == 0, out


# ---------------------------------------------------------------- 6. writing text that isn't UTF-8
def test_annotate_with_a_name_in_another_encoding_leaves_signoff_toml_unchanged(repo):
    before = (repo.d / "SIGNOFF.toml").read_bytes()
    repo.write("a.py", ["x"])
    code, _, err = run(repo, "annotate", "a.py", "-g", "G0", "-H", "H2", "--reviewed-by",
                       os.fsdecode(b"J\xfcrgen"))
    assert code == 2 and "Traceback" not in err
    assert (repo.d / "SIGNOFF.toml").read_bytes() == before


def test_attest_of_a_file_name_in_another_encoding_leaves_signoff_toml_unchanged(repo):
    before = (repo.d / "SIGNOFF.toml").read_bytes()
    (repo.d / "src").mkdir()
    (repo.d / os.fsdecode(b"src/bad\xff.py")).write_text("x\n")
    repo.commit("bad name\n\n" + DECL)
    code, _, err = run(repo, "attest", "src", "-H", "H3", "--reviewed-by", "Dev")
    assert code == 2 and "Traceback" not in err
    assert (repo.d / "SIGNOFF.toml").read_bytes() == before


# ---------------------------------------------------------------- 7. symbolic links in the review folder
def test_a_record_file_that_is_a_symlink_is_refused(repo):
    (repo.d / "notes").mkdir()
    (repo.d / "reviews").mkdir()
    (repo.d / "notes" / "r.toml").write_text("")
    os.symlink("../notes/r.toml", repo.d / "reviews" / "link.toml")
    code, out = repo.cli("lint")
    assert code == 2 and "symbolic link" in out


def test_a_review_folder_that_is_a_symlink_is_refused(repo):
    (repo.d / "notes").mkdir()
    os.symlink("notes", repo.d / "reviews")
    code, out = repo.cli("report")
    assert code == 2 and "symbolic link" in out


def test_a_record_file_that_git_ignores_is_not_read(repo):
    repo.write("a.txt", ["x"])
    repo.commit("a\n\n" + DECL)
    repo.write(".gitignore", ["reviews/local.toml"])
    repo.commit("ignore\n\n" + DECL)
    blob = repo.g("rev-parse", "HEAD:a.txt")
    repo.write("reviews/local.toml", [f'[[attestations]]\npath = "a.txt"\nblob = "{blob}"\n{A2_NONE}'])
    assert levels(repo, "a.txt") == ["G3 H1 A0 F-"]


def test_the_project_root_is_no_review_folder(repo):
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write('\n[review]\ndir = "."\n')
    code, out = repo.cli("lint")
    assert code == 2 and "project root" in out


# ---------------------------------------------------------------- 8. history that isn't UTF-8
def test_a_latin_1_commit_message_gives_valid_json(repo):
    repo.write("a.txt", ["x"])
    repo.g("add", "-A")
    tree = repo.g("write-tree")
    parent = repo.g("rev-parse", "HEAD")
    # a commit object written by hand, as an older tool did: Latin-1 bytes and no encoding header
    message = ("a\n\n" + DECL.replace("Reviewed-by: Dev", "Reviewed-by: J\xfcrgen")).encode("latin-1")
    who = b"D\xfcv <d@x> 1700000000 +0000"
    raw = b"tree %s\nparent %s\nauthor %s\ncommitter %s\n\n" % (tree.encode(), parent.encode(), who, who) + message
    sha = subprocess.run(["git", "-C", str(repo.d), "hash-object", "-t", "commit", "-w", "--stdin"], input=raw,
                         capture_output=True, check=True).stdout.decode().strip()
    repo.g("reset", "-q", "--hard", sha)
    for locale in ("C.UTF-8", "C", "en_US.UTF-8"):
        code, out, err = run(repo, "report", "--json", env={"LC_ALL": locale})
        assert code == 0 and "Traceback" not in err, err
        json.loads(out.decode("utf-8"))  # valid UTF-8, whatever the locale


def test_a_users_blame_ignore_revs_file_that_doesnt_exist_changes_nothing(repo, tmp_path):
    config = tmp_path / "gitconfig"
    config.write_text("[blame]\n\tignoreRevsFile = .git-blame-ignore-revs\n")
    repo.write("a.txt", ["x"])
    repo.commit("a\n\n" + DECL)
    code, out, _ = run(repo, "lint", env={"GIT_CONFIG_GLOBAL": str(config)})
    assert code == 0, out


def test_grafts_are_ignored(repo):
    repo.write("a.txt", ["1"])
    repo.commit("first\n\n" + DECL)
    repo.write("a.txt", ["1", "2"])
    second = repo.commit("second\n\n" + DECL.replace("H1", "H3"))
    before = levels(repo, "a.txt")
    (repo.d / ".git" / "info").mkdir(exist_ok=True)
    (repo.d / ".git" / "info" / "grafts").write_text(second + "\n")  # HEAD as a root commit
    assert levels(repo, "a.txt") == before


# ---------------------------------------------------------------- smaller ones
def test_output_that_cant_be_written_exits_2(repo):
    with open("/dev/full", "w") as full:
        p = subprocess.run([sys.executable, "-m", "aisignoff", "report", "--json"], cwd=repo.d, stdout=full,
                           stderr=subprocess.PIPE, text=True)
    assert p.returncode == 2 and "Traceback" not in p.stderr


def test_pr_body_with_a_template_that_isnt_utf_8_exits_2(repo):
    (repo.d / ".github").mkdir()
    (repo.d / ".github" / "pull_request_template.md").write_bytes(b"caf\xe9\n")
    code, _, err = run(repo, "pr-body", "--offline")
    assert code == 2 and "Traceback" not in err and "UTF-8" in err


def test_badge_commits_doesnt_count_what_lint_rejects(repo):
    repo.write("a.txt", ["x"])
    repo.commit("a\n\n" + DECL.replace("AI-Review: A0", "AI-Review: A2"))  # names no reviewer
    repo.write("a.txt", ["y"])
    repo.commit("b\n\n" + DECL.replace("Human-Review: H1", "Human-Review: h1"))
    code, out = repo.cli("badge", "--commits", "--out", "out")
    assert code == 0, out
    assert "A2" not in json.loads((repo.d / "out" / "ai-review.json").read_text())["message"]
    assert "H1" not in json.loads((repo.d / "out" / "ai-human-review.json").read_text())["message"].split("·")[-1]


def test_self_check_wordings():
    assert mentions_self_check("Claude Opus, same-session")
    assert mentions_self_check("Claude Opus, self‑check")
    assert not mentions_self_check("Claude Opus, new session, unlike the generating session")


def test_model_boxes_count_after_the_last_generation_box():
    text = "- [ ] **G0** x\n- [x] **Claude Opus** (Anthropic)\n- [x] **G3** x\n- [x] **H1** x\n"
    assert parse_checkboxes(text, "Dev", "PR")[0].names == ()


def test_a_key_line_below_a_box_isnt_part_of_it():
    text = ("- [x] **G3** x\n- [x] **Claude Opus** (Anthropic)\n  version 5.5\n- [x] **H1** x\n"
            "- [x] **Other:** GPT Sol (OpenAI)\nAssisted-by: x\n")
    pieces = parse_checkboxes(text, "Dev", "PR")
    assert pieces[0].names == ("Claude Opus (Anthropic)",)  # the Other box after H1 names no model
    text = "- [x] **G3** x\n- [x] **Other:** GPT Sol (OpenAI)\nAssisted-by: x\n- [x] **H1** x\n"
    assert parse_checkboxes(text, "Dev", "PR")[0].names == ("GPT Sol (OpenAI)",)


def test_the_findings_value_is_normalised():
    assert findings_line("AI-Review-Findings: **Minor.**\n") == "minor"
    assert findings_line("AI-Review-Findings: high\n") == "high"


def test_correct_refuses_an_entry_lint_would_reject(repo):
    before = (repo.d / "SIGNOFF.toml").read_text()
    code, out = repo.cli("correct", "HEAD", "-g", "G1")
    assert code == 2 and "G1 needs Assisted-by" in out
    assert (repo.d / "SIGNOFF.toml").read_text() == before


def test_attest_refuses_a0(repo):
    repo.write("a.txt", ["x"])
    repo.commit("a\n\n" + DECL)
    code, out = repo.cli("attest", "a.txt", "-a", "A0")
    assert code == 2 and "A0 means no AI review" in out


def test_a_dangling_signoff_toml_is_a_configuration_error(repo):
    (repo.d / "SIGNOFF.toml").unlink()
    os.symlink("missing.toml", repo.d / "SIGNOFF.toml")
    code, out = repo.cli("lint")
    assert code == 2 and "symbolic link" in out
