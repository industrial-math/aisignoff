"""[history] ai-reviews-since: the AI reviews recorded up to a commit of the default branch (its own included) count
for nothing, A0 and F-; fresh reviews recorded after it count. Reviews aren't a property of a line like its
generation: starting them fresh is how a repository settles reviews it can't or won't repair."""
import json

import pytest

from aisignoff.config import ConfigError, load
from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0\n"
A1 = 'AI-Review = "A1"\nAI-Reviewed-by = "Claude Opus 5 (Anthropic), new session"\nAI-Review-Findings = "{f}"'


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("f.py", ["x", "y"])
    # an AI review that broke a rule in a message (A2 without a reviewer, an invalid findings line): not read (0.37.0)
    r.sha = r.commit("f\n\nAI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A2\n"
                     "AI-Review-Findings: high\n")
    r.write("reviews/old.toml", [f'[[attestations]]\ncommit = "{r.sha}"\n' + A1.format(f="critical")])
    r.old = r.commit("old review\n\n" + D0)
    return r


def since(repo, rev):
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{rev}"\n')
    return repo.commit("start the AI reviews fresh\n\n" + D0)


def f_py(repo):
    code, out = repo.cli("report", "--json")
    assert code == 0, out
    return next(x for x in json.loads(out)["files"] if x["path"] == "f.py")


def test_reviews_up_to_the_commit_are_reset(repo):
    # the message's broken review isn't read (0.37.0): the record counts until the reviews start fresh
    assert repo.cli("lint")[0] == 0
    assert (f_py(repo)["AI-Review"], f_py(repo)["Findings"]) == ("A1", "F3")
    since(repo, repo.old)
    f = f_py(repo)
    assert (f["AI-Review"], f["Findings"]) == ("A0", "F-")
    code, out = repo.cli("lint")
    assert code == 0, out


def test_a_reset_self_record_counts_for_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "s").mkdir()
    r = Repo(tmp_path / "s", TOML)
    r.write("f.py", ["x"])
    r.write("reviews/self.toml", ['[[attestations]]\ncommit = "self"\n' + A1.format(f="major")])
    sha = r.commit("f\n\n" + D0)
    assert (f_py(r)["AI-Review"], f_py(r)["Findings"]) == ("A1", "F2")
    since(r, sha)
    assert (f_py(r)["AI-Review"], f_py(r)["Findings"]) == ("A0", "F-") and r.cli("lint")[0] == 0


def test_reviews_recorded_after_the_commit_count(repo):
    start = since(repo, repo.old)
    repo.write("reviews/new.toml", [f'[[attestations]]\ncommit = "{repo.sha}"\n' + A1.format(f="minor")])
    repo.commit("fresh review\n\n" + D0)
    f = f_py(repo)
    assert (f["AI-Review"], f["Findings"]) == ("A1", "F1")
    repo.write("g.py", ["z"])
    repo.write("reviews/g.toml", ['[[attestations]]\ncommit = "self"\npath = "g.py"\n' + A1.format(f="none")])
    repo.commit("g\n\n" + D0)
    code, out = repo.cli("report", "--json")
    g = next(x for x in json.loads(out)["files"] if x["path"] == "g.py")
    assert (g["AI-Review"], g["Findings"]) == ("A1", "F0")
    assert start


def test_a_record_reset_by_the_setting_may_be_deleted(repo, tmp_path):
    since(repo, repo.old)
    repo.g("switch", "-qc", "drop")
    (repo.d / "reviews/old.toml").unlink()
    repo.commit("drop the reset record")
    d = tmp_path / "d.md"
    d.write_text(D0)
    code, out = repo.cli("lint", "--declare-from", str(d), "--base", "main")
    assert code == 0, out


def test_badge_commits_counts_a_reset_review_as_a0(repo, tmp_path):
    since(repo, repo.sha)
    code, out = repo.cli("badge", "--commits", "--out", str(tmp_path / "b"))
    assert code == 0, out
    assert "A2" not in json.loads((tmp_path / "b" / "ai-review.json").read_text())["message"]


def test_the_setting_names_a_commit_of_the_default_branch(repo, tmp_path):
    (repo.d / "SIGNOFF.toml").write_text(TOML + 'ai-reviews-since = ""\n')
    with pytest.raises(ConfigError, match="ai-reviews-since"):
        load(repo.d)
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{"deadbeef" * 5}"\n')
    code, out = repo.cli("lint")
    assert code == 2 and f"ai-reviews-since: {'deadbeef' * 5} is not a commit of the default branch" in out
