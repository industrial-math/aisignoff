"""protect alone needs two commits to compare, and names that mean one of them (0.62.0): a green result never comes from
a comparison of the proposal with itself."""
import pytest

from test_review_018 import no_ci  # noqa: F401
from test_split_checks import CONFIG, HIST, proposal


@pytest.fixture
def r(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write(CONFIG, [HIST, "# a comment"])
    r.commit("change policy")
    return r


def test_a_tag_of_the_targets_name_is_refused(r):
    r.g("tag", "main", "topic")
    code, out = r.cli("protect", "--base", "main")
    assert code == 2 and "--base main is ambiguous" in out and "refs/heads/main" in out, out
    for base in ("refs/heads/main", r.g("rev-parse", "refs/heads/main")):
        code, out = r.cli("protect", "--base", base)
        assert code == 1 and "protected change: SIGNOFF.toml" in out, out


def test_an_ambiguous_preview_topic_is_refused(r):
    r.g("tag", "topic", "main")
    r.g("switch", "-q", "--detach", "main")
    r.g("merge", "-q", "--no-ff", "-m", "preview", "refs/heads/topic")
    code, out = r.cli("protect", "--base", "main", "--preview-topic", "topic")
    assert code == 2 and "--preview-topic topic is ambiguous" in out, out
    assert r.cli("protect", "--base", "main", "--preview-topic", "refs/heads/topic")[0] == 1


@pytest.mark.parametrize("base", ["HEAD", "topic", "refs/tags/same"])
def test_equal_endpoints_are_no_comparison(r, base):
    r.g("tag", "same", "topic")
    code, out = r.cli("protect", "--base", base)
    assert code == 2 and "nothing to compare" in out and "No protected changes" not in out, out


def test_diverged_commits_are_still_compared(r):
    r.g("switch", "-q", "main")
    r.write("g", ["advance"])
    r.commit("advance")
    r.g("switch", "-q", "topic")
    assert r.cli("protect", "--base", "main")[0] == 1
