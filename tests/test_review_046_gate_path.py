"""One path for the gate's judgement of a review of a commit (0.46.0, the maintainer's decision on GPT Astra's fourth
finding of the review of 0.45.1). A review pull request's entry is judged by the gate's rules of the path where the
lines it covers are now, the file's current name, whichever way the entry is spelled: with path, the file's name in
the commit, or without path. An entry whose file no longer exists is judged by the rules for "**". attest --commit
judges its reviewer the same way before it writes."""
import pytest

from test_reviews_0331 import D0, desc, repo  # noqa: F401

REVIEWER = "Reviewer, new session"


def gate(strict, catch_all=0):
    return (f'version = 1\ninherit = false\n[[model]]\nname = "Reviewer"\ntier = 1\n[[develop]]\npath = "**"\n'
            f'[[review]]\npath = "**"\nmin-tier = {catch_all}\n[[review]]\npath = "{strict}"\nmin-tier = 2\n')


def renamed(repo, rules, delete=False):
    """A commit that changed only old, renamed to new (or deleted) since; the gate has RULES."""
    repo.write(".github/aisignoff-gate.toml", [rules])
    repo.commit("gate\n\n" + D0)
    repo.write("old", ["review me"])
    c = repo.commit("old\n\n" + D0)
    if delete:
        repo.g("rm", "-q", "old")
    else:
        repo.g("mv", "old", "new")
    repo.commit("move on\n\n" + D0)
    return c


def review(repo, tmp_path, c, *path, branch):
    repo.g("switch", "-q", "main")
    repo.g("switch", "-qc", branch)
    attested = repo.cli("attest", "--commit", c, *path, "-a", "A1", "--ai-reviewed-by", REVIEWER, "--findings", "none",
                        "--to", "reviews/r.toml")
    if attested[0] == 0:
        repo.commit("review")
    checked = repo.cli("lint", "--declare-from", desc(tmp_path, ""), "--base", "main")
    return attested, checked


@pytest.mark.parametrize("strict,ok", [("old", True), ("new", False)])
def test_both_spellings_are_judged_by_the_name_now(repo, tmp_path, strict, ok):
    # GPT Astra's pathrule.py: only the rule of the name now counts, with path = "old" or without a path
    c = renamed(repo, gate(strict))
    for n, path in enumerate((("old",), ())):
        (code, out), (lint, lout) = review(repo, tmp_path, c, *path, branch=f"r{n}")
        if ok:
            assert code == 0 and lint == 0, (out, lout)
        else:
            assert code == 2 and "needs tier 2 for an A1 review of new" in out, out
            repo.write("reviews/r.toml", ["version = 1", "[[attestations]]", f'commit = "{c}"',
                                          *([f'path = "{path[0]}"'] if path else []), 'AI-Review = "A1"',
                                          f'AI-Reviewed-by = "{REVIEWER}"', 'AI-Review-Findings = "none"'])
            repo.commit("written by hand")
            lint, lout = repo.cli("lint", "--declare-from", desc(tmp_path, ""), "--base", "main")
            assert lint == 1 and "needs tier 2 for an A1 review of new" in lout, lout


@pytest.mark.parametrize("catch_all,ok", [(0, True), (2, False)])
def test_a_file_that_is_gone_is_judged_by_the_rules_for_everything(repo, tmp_path, catch_all, ok):
    c = renamed(repo, gate("old", catch_all), delete=True)
    repo.g("switch", "-qc", "review")
    repo.write("reviews/r.toml", ["version = 1", "[[attestations]]", f'commit = "{c}"', 'path = "old"',
                                  'AI-Review = "A1"', f'AI-Reviewed-by = "{REVIEWER}"', 'AI-Review-Findings = "none"'])
    repo.commit("a review of a file that is gone")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, ""), "--base", "main")
    assert (code == 0) == ok and ("needs tier 2 for an A1 review of this change" in out) != ok, out
