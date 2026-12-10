"""One AI review of each target per change (0.38.0, the decision on finding 2 of the core logic in the review of
0.37.0): among the record entries one pull request adds, no two may name the same target, which the check before the
merge says; 'aisignoff attest' refuses a second one and records a second round in the entry of the first with --update
last or --update max. A landed duplicate isn't judged, and a later pull request may review the same target again."""
import pytest

from aisignoff.cli import replace_tables
from aisignoff.config import parse_record_file
from aisignoff.pullrequest import duplicate_records, same_target
from test_review_018 import Repo, no_ci  # noqa: F401

DECL = "AI-Generation: G3\nHuman-Review: H1\nAssisted-by: Claude Opus 5.5 (Anthropic)\nReviewed-by: Dev\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    r = Repo(d)
    r.write("a.py", ["one", "two"])
    r.write("b.py", ["b"])
    r.commit("base\n\n" + DECL)
    (tmp_path / "desc.md").write_text(DECL)
    r.desc = str(tmp_path / "desc.md")
    return r


def entry(commit="self", path=None, level="A1", findings="none", blob=None):
    lines = ["[[attestations]]"] + [f'commit = "{commit}"'] * bool(commit) + [f'path = "{path}"'] * bool(path)
    lines += [f'blob = "{blob}"'] * bool(blob)
    return lines + [f'AI-Review = "{level}"', 'AI-Reviewed-by = "GPT Sol (OpenAI), new session"',
                    f'AI-Review-Findings = "{findings}"', ""]


def change(r):
    r.g("checkout", "-q", "-b", "pr")
    r.write("a.py", ["one", "two", "three"])
    r.write("b.py", ["b", "c"])
    r.commit("change")


def attest(r, *args, level="A1", findings="none", reviewer="GPT Sol (OpenAI), new session"):
    return r.cli("attest", "-a", level, "--findings", findings, "--ai-reviewed-by", reviewer, *args)


def check(r):
    return r.cli("lint", "--declare-from", r.desc, "--base", "main")


# ---------------------------------------------------------------- the rule
def test_which_targets_are_the_same():
    def a(**k):
        return parse_record_file("\n".join(entry(**k)), "r.toml")[0]
    blob = "b" * 40
    assert same_target(a(), a(path="a.py"))  # without a path: every file
    assert same_target(a(path="a.py"), a(path="a.py"))
    assert not same_target(a(path="a.py"), a(path="b.py"))
    assert same_target(a(commit="c" * 40), a(commit="c" * 40, path="a.py"))
    assert not same_target(a(commit="c" * 40), a())
    assert same_target(a(commit=None, path="a.py", blob=blob), a(commit=None, path="a.py", blob=blob))
    assert not same_target(a(commit=None, path="a.py", blob=blob), a(commit=None, path="b.py", blob=blob))
    found = duplicate_records([a(), a(path="b.py")])
    assert len(found) == 1 and "r.toml [[attestations]] entry 1 (this change in every file)" in found[0], found


def test_two_self_records_of_one_change_fail_the_check(repo):
    change(repo)
    repo.write("reviews/one.toml", entry())
    repo.write("reviews/two.toml", entry(findings="minor"))
    repo.commit("two reviews")
    code, out = check(repo)
    assert code == 1 and "reviews/one.toml [[attestations]] entry 1" in out and "reviews/two.toml" in out, out
    assert "--update" in out, out


def test_self_without_a_path_next_to_one_with_a_path_fails(repo):
    change(repo)
    repo.write("reviews/one.toml", entry() + entry(path="a.py"))
    repo.commit("a review")
    code, out = check(repo)
    assert code == 1 and "entry 1 (this change in every file) and reviews/one.toml [[attestations]] entry 2" in out, out


def test_self_records_of_different_files_pass(repo):
    change(repo)
    repo.write("reviews/one.toml", entry(path="a.py"))
    repo.write("reviews/two.toml", entry(path="b.py"))
    repo.commit("two reviews")
    code, out = check(repo)
    assert code == 0, out


def test_a_review_pull_request_records_each_commit_once(repo):
    landed = repo.g("rev-parse", "HEAD")
    repo.g("checkout", "-q", "-b", "review")
    repo.write("reviews/one.toml", entry(commit=landed, path="a.py") + entry(commit=landed, path="b.py"))
    repo.commit("a review")
    code, out = check(repo)
    assert code == 0, out
    repo.write("reviews/two.toml", entry(commit=landed))
    repo.commit("another")
    code, out = check(repo)
    assert code == 1 and out.count("review the same target") == 2, out


def test_a_landed_duplicate_isnt_judged_and_a_later_review_may_repeat_a_target(repo):
    landed = repo.g("rev-parse", "HEAD")
    # on the default branch directly: no check before the merge saw it, and lint of history doesn't judge it
    repo.write("reviews/one.toml", entry(commit=landed))
    repo.write("reviews/two.toml", entry(commit=landed, findings="minor"))
    repo.commit("two reviews of one commit")
    code, out = repo.cli("lint")
    assert code == 0, out
    # a later pull request reviews the same commit again: the review after a fix
    repo.g("checkout", "-q", "-b", "again")
    code, out = attest(repo, "--commit", landed, "--to", "reviews/three.toml")
    assert code == 0, out
    repo.commit("again")
    code, out = check(repo)
    assert code == 0, out


# ---------------------------------------------------------------- attest
def test_attest_refuses_a_second_review_of_the_same_target(repo):
    change(repo)
    code, out = attest(repo, "--self")
    assert code == 0, out
    repo.commit("review 1")
    for args in (["--self"], ["--self", "a.py"]):
        code, out = attest(repo, *args, findings="minor")
        assert code == 2 and "--update last" in out and "--update max" in out, out
    # another file is another target
    code, out = attest(repo, "--commit", repo.g("rev-parse", "main"), "--to", "reviews/landed.toml")
    assert code == 0, out


def test_update_last_replaces_the_entry(repo):
    change(repo)
    code, out = attest(repo, "--self", "--to", "reviews/pr.toml", level="A2", findings="critical",
                       reviewer="GPT Sol (OpenAI), reviews/r1.md")
    assert code == 0, out
    repo.write("reviews/r1.md", ["first round"])
    repo.commit("review 1")
    # shallower: it can't clear the A2's finding
    code, out = attest(repo, "--self", "--update", "last")
    assert code == 2 and "use --update max" in out, out
    code, out = attest(repo, "--self", "--update", "last", level="A2", reviewer="GPT Sol (OpenAI), reviews/r2.md")
    assert code == 0, out
    entries = parse_record_file((repo.d / "reviews/pr.toml").read_text(), "pr.toml")
    assert len(entries) == 1 and entries[0].commit == "self" and entries[0].values == {
        "AI-Review": "A2", "AI-Reviewed-by": ("GPT Sol (OpenAI), reviews/r2.md",), "AI-Review-Findings": "none"}
    assert (repo.d / "reviews/r1.md").exists()  # the report of the first round stays
    # the same again: nothing would change, so the record would keep its commit
    code, out = attest(repo, "--self", "--update", "last", level="A2", reviewer="GPT Sol (OpenAI), reviews/r2.md")
    assert code == 2 and "would stay as it is" in out, out


def test_update_max_keeps_the_deeper_review_and_the_worse_findings(repo):
    change(repo)
    code, out = attest(repo, "--self", "--to", "reviews/pr.toml", level="A2", findings="minor",
                       reviewer="GPT Sol (OpenAI), reviews/r1.md")
    assert code == 0, out
    code, out = attest(repo, "--self", "--update", "max", findings="major")
    assert code == 0, out
    values = parse_record_file((repo.d / "reviews/pr.toml").read_text(), "pr.toml")[0].values
    assert values == {"AI-Review": "A2", "AI-Reviewed-by": ("GPT Sol (OpenAI), reviews/r1.md",),
                      "AI-Review-Findings": "major"}
    # nothing deeper and nothing worse: it would stay as it is
    code, out = attest(repo, "--self", "--update", "max", findings="none")
    assert code == 2 and "record a review at least as deep with --update last" in out, out
    # on a tie of levels, the new reviewer
    code, out = attest(repo, "--self", "--update", "max", level="A2", findings="none",
                       reviewer="GPT Terra (OpenAI), reviews/r2.md")
    assert code == 0, out
    values = parse_record_file((repo.d / "reviews/pr.toml").read_text(), "pr.toml")[0].values
    assert values["AI-Reviewed-by"] == ("GPT Terra (OpenAI), reviews/r2.md",) and values["AI-Review-Findings"] == "major"


def test_update_needs_an_entry_with_the_same_target(repo):
    change(repo)
    code, out = attest(repo, "--self", "--update", "last")
    assert code == 2 and "no review of these targets yet" in out, out
    code, out = attest(repo, "--self", "a.py", "b.py", "--to", "reviews/pr.toml")
    assert code == 0, out
    # the whole change against two entries of one file each: not one entry to update
    code, out = attest(repo, "--self", "--update", "last", findings="minor")
    assert code == 2 and "attest the same files as the first round" in out, out
    # one of them: the other entry stays as it was
    code, out = attest(repo, "--self", "b.py", "--update", "last", findings="minor")
    assert code == 0, out
    entries = parse_record_file((repo.d / "reviews/pr.toml").read_text(), "pr.toml")
    assert [(e.path, e.values["AI-Review-Findings"]) for e in entries] == [("a.py", "none"), ("b.py", "minor")]
    code, out = attest(repo, "--self", "--update", "last", "--to", "reviews/x.toml")
    assert code == 2 and "goes without --to" in out, out
    code, out = repo.cli("attest", "a.py", "-H", "H2", "--reviewed-by", "Jane", "--update", "last")
    assert code == 2 and "a person's review (-H)" in out, out


def test_replace_tables_keeps_the_rest_of_the_file():
    text = ('# head\nversion = 1\n\n[[attestations]]  # one\ncommit = "self"\npath = "a.py"\n\n# about two\n'
            '[[attestations]]\ncommit = "self"\npath = "b.py"\n')
    out = replace_tables(text, "attestations", {1: ["[[attestations]]", 'commit = "self"', 'path = "a.py"',
                                                    'AI-Review = "A1"']}, 2, "r.toml")
    assert out == ('# head\nversion = 1\n\n[[attestations]]\ncommit = "self"\npath = "a.py"\nAI-Review = "A1"\n\n'
                   '# about two\n[[attestations]]\ncommit = "self"\npath = "b.py"\n')
