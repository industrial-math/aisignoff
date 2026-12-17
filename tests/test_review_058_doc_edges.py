"""Two edges of the docs (review of 0.56.0): a review pull request that a bot opens names its responsible person, and
the check of the review folder's place belongs to history mode."""
import pytest

from test_review_018 import no_ci  # noqa: F401
from test_reviews_0331 import D0, desc, repo  # noqa: F401
from test_split_checks import CONFIG, HIST, STATIC, check, proposal


@pytest.fixture
def review(repo):
    repo.g("switch", "-qc", "topic")
    repo.write("reviews/report.md", ["nothing found"])
    repo.commit("add a report")
    return repo


@pytest.mark.parametrize("command", [("lint",), ("check-pr", "--landing-branch", "main", "--topic", "topic")])
@pytest.mark.parametrize("author,text,said", [
    ("Jane", "", None),  # a person answers for their own review: the description may stay empty
    ("dependabot[bot]", "", "can't take responsibility"),
    ("dependabot[bot]", "Responsible person: @other[bot]\n", "is a bot account"),
    ("dependabot[bot]", "Responsible person: @jane\n", None)])
def test_a_review_opened_by_a_bot_names_who_answers_for_it(review, tmp_path, command, author, text, said):
    command = [review.g("rev-parse", "topic") if c == "topic" else c for c in command]
    code, out = review.cli(*command, "--base", review.g("rev-parse", "main"), "--author", author,
                           "--declare-from", desc(tmp_path, text))
    assert code == (1 if said else 0), out
    assert said is None or said in out


@pytest.mark.parametrize("config,candidate", [(HIST, 1), (STATIC, 0)])
def test_only_history_mode_checks_where_the_review_folder_is(tmp_path, monkeypatch, config, candidate):
    r = proposal(tmp_path, monkeypatch, config + '[review]\ndir = ".github/workflows"\n')
    r.write("f.py", ["changed"])
    r.commit("change")
    got = check(r, (candidate, 0))
    assert ("overlaps host configuration" in got["candidate"]["output"]) is bool(candidate)
