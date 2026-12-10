"""The pull request as a whole (0.43.0, GPT Sol's fifth and Claude Opus's fourth finding of the review of 0.42.0): its
AI-Reviewed-by names all reviewers of the self entries of the highest level, in the order of the record files' paths and
their entries, as contract 5.5 names them on a line; its AI-Review-Findings stay the most severe of all its self
entries, which may be another entry's than the reviewers named."""
import json

from test_review_018 import no_ci  # noqa: F401
from test_review_041_self_blobs import attest, branch, repo  # noqa: F401


def whole(r):
    code, out = r.cli("report", "--json", "--declare-from", r.desc, "--base", "main")
    assert code == 0, out
    pr = json.loads(out)["pull_request"]
    return pr["AI-Review"], pr["AI-Reviewed-by"], pr["AI-Review-Findings"]


def record(r, name, level, findings, reviewer):
    code, out = attest(r, name=name, level=level, findings=findings, reviewer=reviewer)
    assert code == 0, out


def test_all_reviewers_of_the_highest_level_in_the_order_of_the_files(repo):
    branch(repo)
    record(repo, "b", "A1", "none", "Claude Opus 6 (Anthropic)")
    record(repo, "a", "A1", "major", "GPT Sol 6.2 (OpenAI)")
    repo.commit("two reviews")
    assert whole(repo) == ("A1", ["GPT Sol 6.2 (OpenAI), reviews/a.md", "Claude Opus 6 (Anthropic), reviews/b.md"],
                           "major")


def test_a_shallower_entrys_reviewer_isnt_named_but_its_findings_count(repo):
    branch(repo)
    record(repo, "a", "A2", "none", "GPT Sol 6.2 (OpenAI)")
    record(repo, "b", "A1", "major", "Claude Opus 6 (Anthropic)")
    repo.commit("two reviews")
    assert whole(repo) == ("A2", ["GPT Sol 6.2 (OpenAI), reviews/a.md"], "major")


def test_without_a_self_entry_the_change_is_a0(repo):
    branch(repo)
    level, names, findings = whole(repo)
    assert level == "A0" and not names and findings is None
