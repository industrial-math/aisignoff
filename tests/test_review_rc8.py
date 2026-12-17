"""The fixes of 1.0.0rc8, from the two reviews of 1.0.0rc7: the report must be a file of the change, the
findings line is read only next to A2 and A3 (now also A1), .git-blame-ignore-revs is protected, and the model
name heuristics. (The severity threshold of rc8 gave way to the findings axis: test_findings.py.)"""
import pytest

from aisignoff.cli import main
from aisignoff.model import Declaration, _same_model, mentions_self_check, validate

from test_aisignoff import write
from test_history import BASE_TOML, commit, git, repo  # noqa: F401

G3_A2 = ("AI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"
         "AI-Review: A2\nAI-Reviewed-by: GPT Sol (OpenAI), {report}\nAI-Review-Findings: {findings}\n")


def a2(findings="none", report="reviews/r.md"):
    return G3_A2.format(findings=findings, report=report)


def lint(root, *args, capsys):
    capsys.readouterr()
    code = main(["--root", str(root), "lint", *args])
    return code, capsys.readouterr().out


DECLARED = "AI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"


def pr(root, tmp_path, text, capsys, *more):
    """The check before the merge. 0.37.0: TEXT's AI review (A1-A3) is the change's "self" record, which the
    reviewer adds to the branch; the description declares generation and human review only."""
    from aisignoff.history import message_ai_review, parse_trailers
    desc = tmp_path.parent / f"{tmp_path.name}-description.md"
    desc.write_text(DECLARED)
    level = message_ai_review(text)
    record = root / "reviews" / "self.toml"
    if level:
        names = [line.split(":", 1)[1].strip() for line in text.split("\n") if line.startswith("AI-Reviewed-by:")]
        found = [line.split(":", 1)[1].strip() for line in text.split("\n") if line.startswith("AI-Review-Findings:")]
        found = [f for f in found if f]
        sol = "GPT Sol (OpenAI)"
        model, report = (sol, names[0][len(sol) + 2:]) if names[0].startswith(sol) else (names[0], "")
        body = (f'AI-Review = "{level}"\nAI-Reviewed-by = "{model}"\n'
                + (f'AI-Review-Report = "{report}"\n' if report else "")
                + (f'AI-Review-Findings = "{max(found, key=["none", "trivial", "minor", "major", "critical"].index)}"\n'
                   if found else ""))
        # 0.41.0: one entry per file of the change, with its content at HEAD
        start = git(root, "merge-base", "HEAD", "main")
        files = [f for f in git(root, "diff", "--name-only", start, "HEAD").split("\n") if f and not f.startswith("reviews/")]
        write(root, "reviews/self.toml", "".join(f'[[attestations]]\ncommit = "self"\npath = "{f}"\n'
                                                 f'blob = "{git(root, "rev-parse", f"HEAD:{f}")}"\n' + body
                                                 for f in files))
        # 0.43.0: the check reads the record files of the commits; the record is committed for the check alone
        git(root, "add", "reviews/self.toml")
        git(root, "commit", "-q", "-m", "the record", "--", "reviews/self.toml")
    try:
        return lint(root, "--declare-from", str(desc), "--base", "main", "--author", "jane", *more, capsys=capsys)
    finally:
        if level:
            git(root, "reset", "-q", "--soft", "HEAD^")
            git(root, "reset", "-q", "--", "reviews/self.toml")
        record.unlink(missing_ok=True)


# ------------------------------------------------------------------ the report is a file of the change
@pytest.fixture
def feature(repo):
    write(repo, "reviews/old.md", "# an earlier review\n")
    commit(repo, "an earlier pull request's report", a2(report="reviews/old.md"))
    git(repo, "checkout", "-q", "-b", "feature")
    write(repo, "solver.py", "changed\n")
    commit(repo, "change")
    return repo


def test_the_report_must_be_added_or_modified_by_the_change(feature, tmp_path, capsys):
    code, out = pr(feature, tmp_path, a2(report="reviews/old.md"), capsys)
    assert code == 1 and "reviews/old.md isn't part of this change: it was there before" in out
    for name in ("README.md", "SIGNOFF.toml", "solver.py"):
        write(feature, "README.md", "# readme\n") if name == "README.md" else None
        if name == "README.md":
            commit(feature, "readme on the branch")  # part of the change now: skip, checked below
            continue
        code, out = pr(feature, tmp_path, a2(report=name), capsys)
        assert code == 1 and f"{name} isn't part of this change" in out or name == "solver.py"
    code, out = pr(feature, tmp_path, a2(report="../../../../../../../../etc/hostname"), capsys)
    assert code == 1 and "is outside the repository" in out
    # a report of this change, also one whose path has a space; since 0.45.0 a committed one (a report only in the
    # work tree doesn't count, test_review_045_records)
    write(feature, "reviews/pull 7.md", "# this review\n")
    code, out = pr(feature, tmp_path, a2(report="reviews/pull 7.md"), capsys)
    assert code == 1 and "isn't committed" in out, out
    commit(feature, "the report")
    assert pr(feature, tmp_path, a2(report="reviews/pull 7.md"), capsys)[0] == 0
    write(feature, "reviews/new.md", "# this review\n")
    commit(feature, "another report")
    assert pr(feature, tmp_path, a2(report="reviews/new.md"), capsys)[0] == 0
    # an earlier report stays as it was recorded: a change that modifies it fails (0.44.0: in its commits, which the
    # add-only check reads)
    write(feature, "reviews/old.md", "# replaced by this review\n")
    commit(feature, "modify the earlier report")
    code, out = pr(feature, tmp_path, a2(report="reviews/old.md"), capsys)
    assert code == 1 and "the change modifies reviews/old.md" in out


def test_a_report_without_a_model_fails(feature, tmp_path, capsys):
    write(feature, "reviews/new.md", "# this review\n")
    text = a2().replace("GPT Sol (OpenAI), reviews/r.md", "reviews/new.md")
    code, out = pr(feature, tmp_path, text, capsys)
    assert code == 1 and "AI-Reviewed-by names 'reviews/new.md'" in out


# ------------------------------------------------------------------ the findings line
def test_the_findings_are_required_for_a1_to_a3(feature, tmp_path, capsys):
    a1 = "AI-Review: A1\nAI-Reviewed-by: Claude Opus, new session\n"
    # A1 gives its findings, but needs no report
    for value in ("none", "major"):
        assert pr(feature, tmp_path, a1 + f"AI-Review-Findings: {value}\n", capsys)[0] == 0
    code, out = pr(feature, tmp_path, a1, capsys)
    assert code == 1 and "A1 needs a line 'AI-Review-Findings:'" in out
    write(feature, "reviews/new.md", "# this review\n")
    commit(feature, "the report")  # since 0.45.0 the report is committed
    assert pr(feature, tmp_path, a2("critical", "reviews/new.md"), capsys)[0] == 0
    # a description's findings line says where AI reviews go now (0.37.0); left empty, it is an older template's
    desc = tmp_path.parent / "d.md"
    desc.write_text(DECLARED + "AI-Review-Findings: n/a\n")
    code, out = lint(feature, "--declare-from", str(desc), "--base", "main", "--author", "jane", capsys=capsys)
    assert code == 1 and "its AI-Review-Findings line" in out
    desc.write_text(DECLARED + "AI-Review-Findings:\n")
    assert lint(feature, "--declare-from", str(desc), "--base", "main", "--author", "jane", capsys=capsys)[0] == 0


# ------------------------------------------------------------------ .git-blame-ignore-revs
def test_a_pull_request_cant_change_the_blame_ignore_file(repo, tmp_path, capsys):
    write(repo, "solver.py", "".join(f"agent {i}\n" for i in range(1, 11)))
    sha = commit(repo, "agent rewrite", "AI-Generation: G3\nAssisted-by: M\nHuman-Review: H0\nReviewed-by: Jane\n"
                                        "AI-Review: A0\n")
    git(repo, "checkout", "-q", "-b", "feature")
    write(repo, ".git-blame-ignore-revs", sha + "\n")
    commit(repo, "ignore it")
    text = ("AI-Generation: G0\nHuman-Review: H2\nReviewed-by: jane\nAI-Review: A0\n")
    code, out = pr(repo, tmp_path, text, capsys)
    assert code == 1 and "edits the entries of .git-blame-ignore-revs" in out
    code, out = pr(repo, tmp_path, text, capsys, "--allow-protected-change")
    assert code == 0 and "edits the entries of .git-blame-ignore-revs (allowed" in out
    # a comment changes no entry
    git(repo, "checkout", "-q", "main")
    write(repo, ".git-blame-ignore-revs", sha + "\n")
    commit(repo, "ignore it on main")
    git(repo, "checkout", "-q", "feature")
    git(repo, "merge", "-q", "main")
    write(repo, ".git-blame-ignore-revs", "# the agent's rewrite\n" + sha + "\n")
    commit(repo, "a comment")
    assert pr(repo, tmp_path, text, capsys)[0] == 0


# ------------------------------------------------------------------ model names
@pytest.mark.parametrize("assisted, reviewer, same", [
    ("Claude Opus (Anthropic)", "claude-opus-5-5, reviews/r.md", True),
    ("claude-opus-5-5", "Claude Opus 5.5 (Anthropic), new session", True),
    ("Claude Opus 5.5 (Anthropic)", "Claude-Opus-5.5, new session", True),
    ("Claude Opus (Anthropic)", "anthropic/claude-opus-5.5", True),
    ("Claude Opus (Anthropic)", "Claude Code (Opus 5.5), reviews/r.md", True),
    ("Claude Opus (Anthropic)", "Claude Opus 5.5 Thinking, reviews/r.md", True),
    ("Claude Opus (Anthropic)", "Opus 5.5 via Claude Code, reviews/r.md", True),
    ("Opus", "Claude Opus 5.5 (Anthropic), reviews/r.md", True),
    ("Claude Code, Claude Opus 5.5 (Anthropic)", "Claude Opus 5.5, reviews/r.md", True),
    ("GPT Sol (OpenAI)", "gpt-sol-2, reviews/r.md", True),
    ("GPT-5.5 Sol (OpenAI)", "GPT 5.5 Sol (OpenAI), new session", True),
    ("Claude Opus (Anthropic)", "Claude Fable 5.2 (Anthropic), reviews/r.md", False),
    ("Claude Code (Claude Opus 5.5)", "Claude Code (Claude Fable 5.2), reviews/r.md", False),
    ("Claude Opus (Anthropic)", "Claude (Fable 5.2), reviews/r.md", False),
    ("Claude", "Claude Fable, reviews/r.md", False),
    ("X", "X Pro, fresh", False),
])
def test_model_names(assisted, reviewer, same):
    assert _same_model(reviewer, (assisted,)) is same


@pytest.mark.parametrize("text, self_check", [
    ("Claude Opus 5.5, self-check", True),
    ("Claude Opus 5.5, the same session", True),
    ("Claude Opus 5.5, new session without the generating session", False),
    ("Claude Opus 5.5, new session, independent of the generating session", False),
    ("Claude Opus 5.5, new session (not the same session)", False),
    ("GPT Sol (OpenAI), not the generating session, reviews/r.md", False),
    ("Claude Opus 5.5, new session without access to the generating session", False),
    ("Claude Fable, outside the generating session", False),
])
def test_self_check_words(text, self_check):
    assert mentions_self_check(text) is self_check
    d = Declaration("G3", "H1", "A1", ("Claude Opus (Anthropic)",), ("Jane",), (text,), "test")
    assert any("self-check" in e for e in validate(d, gate=True)) is self_check


# ------------------------------------------------------------------ the open items of the first round


def test_a_review_in_a_landed_commit_message_is_a_note(repo, capsys):
    # 0.37.0: not read, and said once (the note about a misspelt findings line went with the findings of messages)
    write(repo, "reviews/r.md", "# review\n")
    commit(repo, "typo", a2("none").replace("AI-Review-Findings: none", "AI-Review-Finding: major"))
    code, out = lint(repo, capsys=capsys)
    assert code == 0 and "name an AI review in their message" in out
    assert lint(repo, "--strict", capsys=capsys)[0] == 0  # a note, never a failure (0.28.0)
