"""A landed record whose hash has the other object format's length stops every command, so a pull request can delete it
like any record file that can't be read (0.59.0, contract 4.4.4), and the commit badge counts no review of it.
Reproductions of GPT Astra's second finding of the review of 0.58.0."""
import json

import pytest

from test_review_018 import DECL, no_ci  # noqa: F401
from test_review_058_hash_widths import repo, wrong  # noqa: F401


def landed(r, name, blob, commit="self", path="f"):
    r.write(name, ["[[attestations]]", f'commit = "{commit}"', *([f'path = "{path}"'] if path else []),
                   *([f'blob = "{blob}"'] if blob else []), 'AI-Review = "A1"', 'AI-Reviewed-by = "Nova"',
                   'AI-Review-Findings = "none"'])


def check(r):
    desc = r.d.parent / "description"
    desc.write_text(DECL)
    args = ("--base", "main", "--declare-from", str(desc), "--author", "Dev")
    code, out = r.cli("check-pr", "--landing-branch", "main", "--topic", "topic", *args)
    result = json.loads(out)
    legacy, text = r.cli("lint", *args)
    assert legacy == code, out + text
    return (code, result["protection"]["status"]), out


def commit_badge(r):
    out = r.d.parent / "badges"
    code, text = r.cli("badge", "--commits", "--out", str(out))
    return code, text if code else json.loads((out / "ai-review.json").read_text())["message"]


def with_self_record(r, hash_of):
    r.write("f", ["a", "b"])
    r.g("add", "f")
    landed(r, "reviews/r.toml", hash_of(r.g("rev-parse", ":f")))
    r.commit("a change and its review\n\n" + DECL)


def test_a_record_with_a_wrong_width_can_be_deleted(repo):
    r = repo
    with_self_record(r, wrong)
    assert r.cli("lint", "--landed")[0] == 2
    assert commit_badge(r) == (0, "A0 100%")
    r.g("switch", "-qc", "topic")
    r.write("g", ["a change that keeps the record"])
    r.commit("keep it")
    assert r.cli("lint")[0] == 2
    r.g("rm", "-q", "reviews/r.toml")
    r.commit("repair")
    codes, out = check(r)
    assert codes == (0, 0), out
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--squash", "topic")
    r.commit("repair (#2)\n\n" + DECL)
    assert r.cli("lint", "--landed")[0] == 0


def test_a_wrong_width_in_a_later_review_is_repaired_the_same_way(repo):
    r = repo
    landed(r, "reviews/r.toml", None, commit=wrong(r.g("rev-parse", "HEAD")), path=None)
    r.commit("a later review")
    r.g("switch", "-qc", "topic")
    r.g("rm", "-q", "reviews/r.toml")
    r.commit("repair")
    codes, out = check(r)
    assert codes == (0, 0), out


def test_a_valid_live_record_stays_add_only(repo):
    r = repo
    with_self_record(r, str)
    assert commit_badge(r) == (0, "A0 67% · A1 33%")
    r.g("switch", "-qc", "topic")
    r.g("rm", "-q", "reviews/r.toml")
    r.commit("delete a live review")
    codes, out = check(r)
    assert codes[0] == 1 and "the change deletes reviews/r.toml" in out, out


def test_the_commit_badge_refuses_an_ignore_file_that_lint_refuses(repo):
    r = repo
    r.write(".git-blame-ignore-revs", [wrong("0" * len(r.g("rev-parse", "HEAD")))])
    r.commit("ignore\n\n" + DECL)
    assert r.cli("lint", "--landed")[0] == 2
    code, out = commit_badge(r)
    assert code == 2 and ".git-blame-ignore-revs line 1" in out, out
