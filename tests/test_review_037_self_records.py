"""AI reviews are recorded only in record files (0.37.0, the decision on finding 3 of the review of the 1.0 contract):
a message declares generation and human review; a change's own review is a record entry commit = "self", added to its
branch by the reviewer before the merge; the gate judges the change's AI review from those records."""
import json

import pytest

from aisignoff.config import ConfigError, parse_record_file
from aisignoff.history import message_ai_review, message_ai_review_problems, parse_message
from aisignoff.project import Project
from test_review_018 import HIST, Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"
REVIEWER = "GPT Sol (OpenAI)"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", ["one", "two"])
    r.commit("base\n\n" + DECL)
    return r


def self_record(r, level="A2", findings="minor", path=None, to="reviews/pr.toml"):
    """The reviewer's record of the change on the current branch, with its report."""
    r.write("reviews/pr.md", ["report"])
    args = ["attest", "--self", "-a", level, "--findings", findings, "--ai-reviewed-by", REVIEWER,
            "--report", "reviews/pr.md", "--to", to]
    code, out = r.cli(*args, *([path] if path else []))
    assert code == 0, out
    return out


def levels(r, name):
    res = {x.path: x for x in Project(r.d).results(quiet=True)}[name]
    return {n: (p.declaration.short(), p.declaration.findings) for p in res.parts for a, b in p.runs
            for n in range(a, b + 1)}


def change(r, branch="pr"):
    r.g("checkout", "-q", "-b", branch)
    r.write("a.py", ["one", "two", "three"])
    r.commit("change\n\n" + DECL)


# ---------------------------------------------------------------- the grammar
def test_a_message_declares_generation_and_human_review_only():
    body = DECL + "AI-Review: A2\nAI-Reviewed-by: GPT Sol (OpenAI)\nAI-Review-Findings: none\n"
    pieces, _ = parse_message(body, "dev", "d")
    assert sorted(pieces) == [0, 1]
    assert message_ai_review(body) == "A2"
    assert message_ai_review("- [x] **A3** x. Model: Y\n- [ ] **A1** z\n") == "A3"
    assert message_ai_review(DECL + "AI-Review: A0\n- [x] **A0** none\n") is None


def test_before_the_merge_an_ai_review_in_the_description_is_an_error():
    found = message_ai_review_problems(DECL + "AI-Review: A2\nAI-Reviewed-by: X\nAI-Review-Findings: none\n"
                                       "- [x] **A1** y\n")
    assert len(found) == 4 and all("record file of the review folder" in p for p in found), found
    assert message_ai_review_problems("AI-Review: TODO\n")  # any level but A0
    # an older template's A0, ticked or not, an "AI-Review: A0" line and an empty findings line are no error
    assert message_ai_review_problems(DECL + "AI-Review: A0\n- [x] **A0** x\n- [ ] **A2** y\nAI-Review-Findings:\n"
                                      "AI-Reviewed-by:\n") == []


# ---------------------------------------------------------------- record files
def test_self_is_for_record_files_only_and_takes_blob_with_a_path():
    entries = parse_record_file('[[attestations]]\ncommit = "self"\npath = "a.py"\nAI-Review = "A1"\n'
                                'AI-Reviewed-by = "M"\n', "r.toml")
    assert entries[0].commit == "self" and entries[0].path == "a.py"
    # 0.41.0: the content it reviewed, with the file's path
    entries = parse_record_file(f'[[attestations]]\ncommit = "self"\nblob = "{"a" * 40}"\npath = "a.py"\n'
                                'AI-Review = "A1"\nAI-Reviewed-by = "M"\n', "r.toml")
    assert entries[0].commit == "self" and entries[0].blob == "a" * 40
    with pytest.raises(ConfigError, match="give its 'path' too"):
        parse_record_file(f'[[attestations]]\ncommit = "self"\nblob = "{"a" * 40}"\nAI-Review = "A1"\n'
                          'AI-Reviewed-by = "M"\n', "r.toml")


@pytest.mark.parametrize("table", ["commits", "attestations"])
def test_signoff_toml_never_takes_self(tmp_path, table):
    (tmp_path / "SIGNOFF.toml").write_text(HIST + f'\n[[{table}]]\ncommit = "self"\nHuman-Review = "H2"\n'
                                           'Reviewed-by = "Jane"\n')
    from aisignoff.config import load
    with pytest.raises(ConfigError, match="record files of the review folder only"):
        load(tmp_path)


# ---------------------------------------------------------------- history
def test_a_landed_messages_ai_review_is_a0_with_a_note(repo):
    repo.write("b.py", ["x"])
    commit = repo.commit("reviewed (#3)\n\n" + DECL + "AI-Review: A2\nAI-Reviewed-by: GPT Sol (OpenAI), r.md\n"
                         "AI-Review-Findings: none\n")
    assert levels(repo, "b.py") == {1: ("G3 H1 A0", None)}
    code, out = repo.cli("lint", "--strict")
    assert code == 0, out
    assert "1 landed commit(s) name an AI review in their message" in out, out
    assert "Use 'aisignoff attest' to record them anew" in out, out
    repo.write("reviews/again.toml", ["[[attestations]]", f'commit = "{commit}"', 'AI-Review = "A1"',
                                      'AI-Reviewed-by = "GPT Sol (OpenAI)"', 'AI-Review-Findings = "none"'])
    repo.commit("Record the review (#4)")
    code, out = repo.cli("lint", "--strict")
    assert code == 0 and "landed commit(s) name an AI review" not in out, out


def test_a_self_record_reviews_the_lines_of_its_landing_commit(repo):
    change(repo)
    self_record(repo, path="a.py")
    repo.commit("review of the change")
    # on the branch, before the merge: the change's lines (its human review waits for the description)
    assert levels(repo, "a.py")[3] == ("G3 -- A2", "minor")
    repo.g("checkout", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "pr", "-m", "Merge pr (#4)\n\n" + DECL)
    got = levels(repo, "a.py")
    assert got[3] == ("G3 H1 A2", "minor") and got[1] == ("G3 H1 A0", None)  # the merge's lines only
    code, out = repo.cli("lint")
    assert code == 0, out


def test_a_self_record_keeps_its_commit_when_the_review_folder_moves(repo):
    change(repo)
    self_record(repo)
    repo.commit("review")
    repo.g("checkout", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "pr", "-m", "Merge pr (#4)\n\n" + DECL)
    repo.g("mv", "reviews", "docs-reviews")
    (repo.d / "SIGNOFF.toml").write_text(HIST + '\n[review]\ndir = "docs-reviews"\n')
    repo.write("a.py", ["one", "two", "three", "four"])
    repo.commit("move the review folder, and a line\n\n" + DECL)
    got = levels(repo, "a.py")
    assert got[3] == ("G3 H1 A2", "minor") and got[4] == ("G3 H1 A0", None)


def test_ai_reviews_since_resets_self_records(repo):
    change(repo)
    self_record(repo)
    repo.commit("review")
    repo.g("checkout", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "pr", "-m", "Merge pr (#4)\n\n" + DECL)
    merge = repo.g("rev-parse", "HEAD")
    (repo.d / "SIGNOFF.toml").write_text(HIST.replace("enabled = true", f'enabled = true\nai-reviews-since = "{merge}"'))
    repo.commit("start fresh\n\n" + DECL)
    assert levels(repo, "a.py")[3] == ("G3 H1 A0", None)


# ---------------------------------------------------------------- the check before the merge
def test_a_change_with_its_self_record_passes_and_the_gate_reads_it(repo, tmp_path):
    change(repo)
    self_record(repo)
    repo.commit("review")
    repo.g("checkout", "-q", "main")
    code, out = repo.pr_check("pr", DECL, tmp_path)
    assert code == 0, out
    desc = tmp_path / "d.md"
    desc.write_text(DECL)
    repo.g("checkout", "-q", "pr")
    code, out = repo.cli("report", "--json", "--declare-from", str(desc), "--author", "dev", "--base", "main")
    pr = json.loads(out)["pull_request"]
    assert pr["applies"], out
    assert pr["AI-Review"] == "A2" and pr["AI-Reviewed-by"] == [REVIEWER] and pr["AI-Review-Findings"] == "minor"


def test_without_a_self_record_a_change_is_a0_and_min_ai_fails(repo, tmp_path):
    (repo.d / ".github").mkdir()
    (repo.d / ".github/aisignoff-gate.toml").write_text(
        'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\nmin-ai = "A1"\n')
    repo.commit("gate\n\n" + DECL)
    change(repo)
    repo.g("checkout", "-q", "main")
    code, out = repo.pr_check("pr", DECL, tmp_path)
    assert code == 1 and "the gate needs at least A1" in out and "declared A0" in out, out
    repo.g("checkout", "-q", "pr")
    self_record(repo, level="A1", findings="none")
    repo.commit("review")
    repo.g("checkout", "-q", "main")
    code, out = repo.pr_check("pr", DECL, tmp_path)
    assert code == 0, out


def test_the_description_cant_declare_an_ai_review(repo, tmp_path):
    change(repo)
    repo.g("checkout", "-q", "main")
    code, out = repo.pr_check("pr", DECL + "AI-Review: A2\nAI-Reviewed-by: GPT Sol (OpenAI), https://x.org/r\n",
                              tmp_path)
    assert code == 1 and "its line 'AI-Review: A2'" in out and "attest --self" in out, out
    code, out = repo.pr_check("pr", DECL + "AI-Review: A0\n", tmp_path)
    assert code == 0, out


def test_a_change_may_add_only_self_records(repo, tmp_path):
    base = repo.g("rev-parse", "HEAD")
    change(repo)
    repo.write("reviews/old.md", ["report"])
    code, out = repo.cli("attest", "--commit", base, "-a", "A2", "--findings", "none", "--ai-reviewed-by",
                         "GPT Sol (OpenAI)", "--report", "reviews/old.md", "--to", "reviews/old.toml")
    assert code == 0, out
    repo.commit("review of another commit, in the change")
    repo.g("checkout", "-q", "main")
    code, out = repo.pr_check("pr", DECL, tmp_path)
    assert code == 1 and "reviews/old.toml [[attestations]] entry 1 names commit" in out, out
    assert 'a change adds only the record of its own review (commit = "self")' in out, out


def test_a_review_pull_request_must_not_use_self(repo, tmp_path):
    repo.g("checkout", "-q", "-b", "review")
    # written by hand: attest --self refuses a branch that changes no file
    repo.write("reviews/pr.md", ["report"])
    repo.write("reviews/pr.toml", ['[[attestations]]', 'commit = "self"', 'path = "a.py"',
                                   f'blob = "{repo.g("rev-parse", "HEAD:a.py")}"', 'AI-Review = "A2"',
                                   f'AI-Reviewed-by = "{REVIEWER}"', 'AI-Review-Findings = "minor"'])
    repo.commit("a review that lands no line")
    repo.g("checkout", "-q", "main")
    code, out = repo.pr_check("review", "A review.\n", tmp_path)
    assert code == 1 and 'names commit = "self", but this pull request only adds files to the review folder' in out


def test_attest_self_refuses_commit_at_and_human_review(repo):
    change(repo)
    for extra in (["--commit", "HEAD"], ["--at", "HEAD", "a.py"], ["-H", "H2", "--reviewed-by", "Jane"]):
        code, out = repo.cli("attest", "--self", "-a", "A1", "--findings", "none", "--ai-reviewed-by", "M", *extra)
        assert code == 2 and "--self records the AI review of the change" in out, (extra, out)


def test_badge_commits_counts_a_change_by_its_self_records(repo, tmp_path):
    change(repo)
    self_record(repo, level="A2")
    repo.commit("review")
    repo.g("checkout", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "pr", "-m", "Merge pr (#4)\n\n" + DECL + "AI-Review: A3\n")
    from aisignoff.changes import count
    found = count(repo.d)
    assert found.ai == {"A0": 2, "A2": 1}, found.ai  # init, base, and the merge by its record; never A3


def test_diff_refuses_an_ai_review_on_the_command_line_with_history(repo):
    code, out = repo.cli("diff", "main", "-g", "G3", "--assisted-by", "M", "-H", "H1", "--reviewed-by", "Dev",
                         "-a", "A1")
    assert code == 2 and "unrecognized arguments: -a A1" in out, out  # no such option of diff (0.38.0)
