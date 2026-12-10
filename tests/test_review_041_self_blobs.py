"""A "self" entry names the file and the content it reviewed (0.41.0, the maintainer's decision of 10 December 2026,
which replaces the shape rules of 0.38.0 to 0.40.0): each entry that a change adds has a path and the blob of that file
as reviewed, and the check before the merge compares it with the file at the change's tip. Nothing else is checked:
not where the record's commit is, nor what follows it. 'attest --self' writes one entry per file, from HEAD, and
replaces the branch's entries of a state of a file that is gone; '--clear' is gone. Several reviews of one change may
be recorded; the reviews one commit records are recorded at once (contract 5.5)."""
import os
import subprocess

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", [f"line {n}" for n in range(1, 21)])
    r.write("b.py", ["b"])
    r.commit("base\n\n" + DECL)
    (tmp_path / "desc.md").write_text(DECL)
    r.desc = str(tmp_path / "desc.md")
    r.tmp = tmp_path
    return r


def edit(r, name, n, text):
    lines = (r.d / name).read_text().splitlines()
    lines[n - 1] = text
    r.write(name, lines)


def attest(r, *paths, findings="none", name="pr", level="A2", reviewer="GPT Sol (OpenAI)"):
    report = f"reviews/{name}.md"
    r.write(report, ["report", findings])
    return r.cli("attest", "--self", "-a", level, "--findings", findings, "--ai-reviewed-by", f"{reviewer}, {report}",
                 "--to", f"reviews/{name}.toml", *paths)


def review(r, *paths, **kw):
    """The reviewer's record of the change on the current branch, with its report, committed."""
    code, out = attest(r, *paths, **kw)
    assert code == 0, out
    return r.commit("review")


def check(r):
    return r.cli("lint", "--declare-from", r.desc, "--base", "main")


def blob(r, rev, path):
    return r.g("rev-parse", f"{rev}:{path}")


def levels(r, name):
    """{line: (AI review, findings level)} of a file."""
    from aisignoff.model import findings_level_of
    from aisignoff.project import Project
    res = {x.path: x for x in Project(r.d).results(quiet=True)}[name]
    return {n: (p.declaration.ai, findings_level_of(p.declaration.findings)) for p in res.parts for a, b in p.runs
            for n in range(a, b + 1)}


def branch(r):
    r.g("checkout", "-q", "-b", "pr")
    edit(r, "a.py", 2, "changed")
    r.commit("change")


# ---------------------------------------------------------------- the entry
def test_attest_self_writes_one_entry_per_file_with_its_blob(repo):
    branch(repo)
    repo.write("c.py", ["new"])
    repo.commit("more")
    code, out = attest(repo)
    assert code == 0, out
    assert "Recorded the A2 review of 2 files of this change in reviews/pr.toml: a.py, c.py." in out, out
    text = (repo.d / "reviews/pr.toml").read_text()
    assert text.count("[[attestations]]") == 2 and 'commit = "self"' in text, text
    assert f'path = "a.py"\nblob = "{blob(repo, "HEAD", "a.py")}"' in text, text
    assert f'path = "c.py"\nblob = "{blob(repo, "HEAD", "c.py")}"' in text, text
    repo.commit("review")
    code, out = check(repo)
    assert code == 0, out


def test_attest_self_names_at_most_ten_files(repo):
    branch(repo)
    for n in range(12):
        repo.write(f"m{n:02}.py", [str(n)])
    repo.commit("many")
    code, out = attest(repo)
    assert code == 0 and "of 13 files" in out and "m08.py and 3 more." in out, out


def test_a_named_path_the_change_doesnt_change_is_an_error(repo):
    branch(repo)
    code, out = attest(repo, "b.py")
    assert code == 2 and "doesn't change b.py" in out, out
    code, out = attest(repo, "a.py")
    assert code == 0 and "1 file of this change" in out and (repo.d / "reviews/pr.toml").read_text().count("[[") == 1


def test_attest_self_refuses_uncommitted_content_of_a_file_it_records(repo):
    branch(repo)
    edit(repo, "a.py", 3, "not committed")
    code, out = attest(repo)
    assert code == 2 and "a.py isn't committed as it is" in out and "commit it first" in out, out
    assert not (repo.d / "reviews/pr.toml").exists()
    repo.write("new.py", ["untracked"])
    code, out = attest(repo, "new.py")
    assert code == 2 and "new.py isn't committed as it is" in out, out
    # other uncommitted files don't matter
    repo.g("checkout", "--", "a.py")
    edit(repo, "b.py", 1, "not committed, not recorded")
    code, out = attest(repo, "a.py")
    assert code == 0, out


def test_attest_self_without_a_change_is_an_error(repo):
    code, out = attest(repo)
    assert code == 2 and "nothing to record" in out, out


def test_clear_is_gone(repo):
    branch(repo)
    code, out = repo.cli("attest", "--clear")
    assert code == 2 and "unrecognized arguments: --clear" in out, out


def test_an_entry_without_path_or_blob_in_a_change_fails(repo):
    branch(repo)
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/r.toml", ['[[attestations]]', 'commit = "self"', 'AI-Review = "A2"',
                                  'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/r.md"', 'AI-Review-Findings = "none"',
                                  '[[attestations]]', 'commit = "self"', 'path = "a.py"', 'AI-Review = "A2"',
                                  'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/r.md"', 'AI-Review-Findings = "none"'])
    repo.commit("a record of 0.40")
    code, out = check(repo)
    assert code == 1, out
    assert "reviews/r.toml entry 1 has neither 'path' nor 'blob'" in out and "reviews/r.toml entry 2 has no 'blob'" in out, out
    assert "'aisignoff attest --self', which writes one entry per file" in out, out


def test_blob_with_self_needs_a_path_and_a_hash_takes_none(repo):
    from aisignoff.config import ConfigError, parse_record_file
    b = "b" * 40
    with pytest.raises(ConfigError, match="give its 'path' too"):
        parse_record_file(f'[[attestations]]\ncommit = "self"\nblob = "{b}"\nAI-Review = "A1"\n'
                          'AI-Reviewed-by = "x"\n', "reviews/r.toml")
    with pytest.raises(ConfigError, match="not both"):
        parse_record_file(f'[[attestations]]\ncommit = "{"c" * 40}"\npath = "a.py"\nblob = "{b}"\nAI-Review = "A1"\n'
                          'AI-Reviewed-by = "x"\n', "reviews/r.toml")
    got = parse_record_file(f'[[attestations]]\ncommit = "self"\npath = "a.py"\nblob = "{b.upper()}"\n'
                            'AI-Review = "A1"\nAI-Reviewed-by = "x"\n', "reviews/r.toml")
    assert got[0].commit == "self" and got[0].path == "a.py" and got[0].blob == b


def test_an_entry_of_a_file_the_change_doesnt_change_fails(repo):
    branch(repo)
    review(repo)
    text = (repo.d / "reviews/pr.toml").read_text()
    text += text[text.index("[[attestations]]"):].replace('path = "a.py"', 'path = "b.py"').replace(
        blob(repo, "HEAD", "a.py"), blob(repo, "HEAD", "b.py"))
    (repo.d / "reviews/pr.toml").write_text(text)
    repo.commit("and b.py")
    code, out = check(repo)
    assert code == 1 and "reviews/pr.toml entry 2 reviewed b.py, and the change doesn't change it" in out, out
    # one of a file the change deletes: it doesn't have it
    repo.g("rm", "-q", "b.py")
    repo.commit("delete b.py")
    code, out = check(repo)
    assert code == 1 and "entry 2 reviewed b.py, and the change doesn't have it" in out, out


# ---------------------------------------------------------------- the check before the merge
def test_a_push_to_a_reviewed_file_fails_and_names_it(repo):
    branch(repo)
    review(repo)
    reviewed = blob(repo, "HEAD", "a.py")
    edit(repo, "a.py", 3, "pushed after the review")
    repo.commit("more")
    code, out = check(repo)
    assert code == 1, out
    assert (f"reviews/pr.toml entry 1 reviewed a.py as {reviewed[:12]}, and the change has it as "
            f"{blob(repo, 'HEAD', 'a.py')[:12]} now: review it again ('aisignoff attest --self a.py')") in out, out
    # also a change of whitespace only
    repo.g("reset", "-q", "--hard", "HEAD~1")
    edit(repo, "a.py", 2, "changed   ")
    repo.commit("whitespace")
    code, out = check(repo)
    assert code == 1 and "entry 1 reviewed a.py as" in out, out


def test_a_push_to_another_file_passes_and_that_file_has_no_review(repo):
    branch(repo)
    review(repo)
    repo.write("c.py", ["never reviewed"])
    repo.commit("more")
    code, out = check(repo)
    assert code == 0, out
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    import json
    files = {f["path"]: f for f in json.loads(out)["files"]}
    assert files["c.py"]["AI-Review"] == "A0", files["c.py"]
    a = [p for p in files["a.py"]["parts"] if p["AI-Review"] == "A2"]
    assert a and a[0]["runs"] == [[2, 2]], files["a.py"]


def test_a_fix_folded_in_under_the_record_fails(repo):
    branch(repo)
    review(repo)
    edit(repo, "a.py", 3, "the fix")
    repo.g("add", "-A")
    repo.g("commit", "-q", "--fixup", "HEAD~1")
    env = {**os.environ, "GIT_SEQUENCE_EDITOR": "true", "GIT_EDITOR": "true"}
    subprocess.run(["git", "-C", str(repo.d), "rebase", "-q", "-i", "--autosquash", "main"], check=True, env=env,
                   capture_output=True)
    assert repo.g("log", "-1", "--format=%s") == "review"  # the record is still the last commit
    code, out = check(repo)
    assert code == 1 and "entry 1 reviewed a.py as" in out, out


def test_a_force_push_that_changes_no_content_passes(repo):
    branch(repo)
    repo.write("c.py", ["new"])
    repo.commit("more")
    review(repo)
    # the change's commits squashed into one, and the record after it: the same content
    repo.g("reset", "-q", "--soft", "main")
    repo.g("commit", "-q", "-m", "one commit")
    code, out = check(repo)
    assert code == 0, out


def test_a_rebase_or_merge_from_main_passes_unless_it_changes_the_file(repo):
    branch(repo)
    review(repo)
    repo.g("checkout", "-q", "main")
    repo.write("other.py", ["main moves on"])
    repo.commit("main moves on\n\n" + DECL)
    repo.g("checkout", "-q", "pr")
    repo.g("tag", "before")
    # a clean rebase that doesn't touch the file
    repo.g("rebase", "-q", "main")
    code, out = check(repo)
    assert code == 0, out
    # a clean merge from main that doesn't touch the file
    repo.g("reset", "-q", "--hard", "before")
    repo.g("merge", "-q", "--no-ff", "-m", "merge main", "main")
    code, out = check(repo)
    assert code == 0, out
    # main changes the reviewed file elsewhere: rebased or merged in, the file is another content now
    repo.g("checkout", "-q", "main")
    edit(repo, "a.py", 19, "main changes a.py")
    repo.commit("main changes a.py\n\n" + DECL)
    repo.g("checkout", "-q", "pr")
    repo.g("reset", "-q", "--hard", "before")
    repo.g("merge", "-q", "--no-ff", "-m", "merge main", "main")
    code, out = check(repo)
    assert code == 1 and "entry 1 reviewed a.py as" in out, out
    repo.g("reset", "-q", "--hard", "before")
    repo.g("rebase", "-q", "main")
    code, out = check(repo)
    assert code == 1 and "entry 1 reviewed a.py as" in out, out
    # reviewed again: the stale entry replaced
    code, out = attest(repo, name="pr-2")
    assert code == 0 and "Removed the entries of earlier states of these files: reviews/pr.toml (deleted" in out, out
    repo.commit("review again")
    code, out = check(repo)
    assert code == 0, out


def test_the_ci_merge_preview_gives_the_branchs_result(repo):
    branch(repo)
    review(repo)
    repo.g("checkout", "-q", "main")
    edit(repo, "a.py", 19, "main changes a.py")
    repo.commit("main changes a.py\n\n" + DECL)
    # the branch itself: its own tip has the reviewed content
    repo.g("checkout", "-q", "pr")
    code, out = check(repo)
    assert code == 0, out
    code, out = repo.pr_check("pr", DECL, repo.tmp)
    assert code == 0, out
    # a push after the review fails in both
    repo.g("checkout", "-q", "pr")
    edit(repo, "a.py", 3, "pushed")
    repo.commit("more")
    code, out = check(repo)
    assert code == 1 and "entry 1 reviewed a.py as" in out, out
    code, out = repo.pr_check("pr", DECL, repo.tmp)
    assert code == 1 and "entry 1 reviewed a.py as" in out, out


def test_a_record_committed_with_the_change_passes(repo):
    # nothing is checked about where the record's commit is: only the content it names
    repo.g("checkout", "-q", "-b", "pr")
    edit(repo, "a.py", 2, "changed")
    repo.commit("change")
    code, out = attest(repo)
    assert code == 0, out
    repo.g("reset", "-q", "--soft", "main")
    repo.g("commit", "-q", "-m", "change and its review")
    code, out = check(repo)
    assert code == 0, out


# ---------------------------------------------------------------- attest --self replaces stale entries
def test_attest_self_replaces_stale_entries_and_keeps_matching_ones(repo):
    branch(repo)
    repo.write("c.py", ["new"])
    repo.commit("more")
    review(repo, name="first")
    review(repo, "c.py", name="second", reviewer="Claude Opus 5.5 (Anthropic)", level="A1")
    edit(repo, "a.py", 3, "a fix")
    repo.commit("a fix")
    code, out = check(repo)
    assert code == 1 and "reviews/first.toml entry 1 reviewed a.py" in out, out
    code, out = attest(repo, "a.py", name="third")
    assert code == 0, out
    assert "Removed the entries of earlier states of these files: reviews/first.toml entry 1." in out, out
    first = (repo.d / "reviews/first.toml").read_text()
    assert 'path = "a.py"' not in first and 'path = "c.py"' in first, first
    assert 'path = "c.py"' in (repo.d / "reviews/second.toml").read_text()  # another reviewer's matching entry stays
    repo.commit("a.py reviewed again")
    code, out = check(repo)
    assert code == 0, out


def test_attest_self_replaces_another_reviewers_stale_entry(repo):
    branch(repo)
    review(repo, name="first")
    review(repo, name="second", reviewer="Claude Opus 5.5 (Anthropic)", level="A1")
    edit(repo, "a.py", 3, "a fix")
    repo.commit("a fix")
    code, out = attest(repo, name="third")
    assert code == 0, out
    assert "reviews/first.toml (deleted" in out and "reviews/second.toml (deleted" in out, out
    assert not (repo.d / "reviews/first.toml").exists() and not (repo.d / "reviews/second.toml").exists()
    assert (repo.d / "reviews/first.md").exists()  # the reports stay
    repo.commit("reviewed again")
    code, out = check(repo)
    assert code == 0, out


def test_a_second_round_with_the_same_bytes_is_a_new_record(repo):
    # GPT Sol's fourth finding of the review of 0.40.0: the same reviewer, level and findings after a fix
    branch(repo)
    review(repo)
    edit(repo, "a.py", 3, "a fix")
    repo.commit("a fix")
    code, out = attest(repo, name="pr-2")
    assert code == 0, out
    status = repo.g("status", "--porcelain")
    assert "reviews/pr-2.toml" in status and "reviews/pr.toml" in status, status
    repo.commit("round 2")
    code, out = check(repo)
    assert code == 0, out


# ---------------------------------------------------------------- several reviews
def test_two_reviewers_with_the_same_entries_combine(repo):
    branch(repo)
    review(repo, name="r1", level="A2", findings="minor")
    review(repo, name="r2", level="A2", findings="none", reviewer="Gemini Pro 3 (Google)")
    code, out = check(repo)
    assert code == 0, out
    import json
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    part = [p for f in json.loads(out)["files"] if f["path"] == "a.py" for p in f["parts"] if p["AI-Review"] == "A2"]
    # recorded at once: the most severe findings of both, and both names, in the order of their record files
    assert part and part[0]["Findings"] == "F1", part
    assert part[0]["AI-Reviewed-by"] == ["GPT Sol (OpenAI), reviews/r1.md",
                                         "Gemini Pro 3 (Google), reviews/r2.md"], part
    # a deeper review recorded at once with a shallower one: the level is the deeper one's, and the findings of both
    review(repo, name="r3", level="A1", findings="major", reviewer="Claude Opus 5.5 (Anthropic)")
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    part = [p for f in json.loads(out)["files"] if f["path"] == "a.py" for p in f["parts"] if p["AI-Review"] == "A2"]
    assert part and part[0]["Findings"] == "F2", part


def test_the_same_file_reviewed_twice_by_one_reviewer_passes(repo):
    branch(repo)
    review(repo, name="r1")
    review(repo, name="r2")
    code, out = check(repo)
    assert code == 0, out


def test_reviews_of_one_commit_combine_after_landing(repo):
    branch(repo)
    review(repo, name="r1", level="A1", findings="critical", reviewer="Claude Opus 5.5 (Anthropic)")
    review(repo, name="r2", level="A2", findings="none")
    repo.g("checkout", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "Change (#1)\n\n" + DECL, "pr")
    # recorded at once by the merge commit: the deeper review is the level, and the findings are the worst of both
    got = levels(repo, "a.py")
    assert got[2] == ("A2", "F3") and got[1] == ("A0", "F-"), got


# ---------------------------------------------------------------- what has landed
def test_landed_entries_of_0_40_still_count(repo):
    branch(repo)
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/r.toml", ['[[attestations]]', 'commit = "self"', 'AI-Review = "A2"',
                                  'AI-Reviewed-by = "GPT Sol (OpenAI), reviews/r.md"', 'AI-Review-Findings = "minor"'])
    repo.commit("a record of 0.40")
    repo.g("checkout", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "Change (#1)\n\n" + DECL, "pr")
    got = levels(repo, "a.py")
    assert got[2] == ("A2", "F1") and got[3] == ("A0", "F-"), got
    code, out = repo.cli("lint")
    assert code == 0, out


def test_history_never_reads_the_blob_of_a_self_entry(repo):
    branch(repo)
    review(repo, findings="minor")
    edit(repo, "a.py", 3, "pushed after the review")
    repo.commit("more")
    # merged past the check: the entry covers the lines its landing commit lands in a.py, as "self" always meant
    repo.g("checkout", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "Change (#1)\n\n" + DECL, "pr")
    got = levels(repo, "a.py")
    assert got[2] == ("A2", "F1") and got[3] == ("A2", "F1") and got[4] == ("A0", "F-"), got
