"""A remote URL that can't be parsed is an input error with a message, and check-pr tells repositories in different
namespaces apart (0.57.0)."""
import json

import pytest

from aisignoff import prbody
from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import proposal

BAD = "https://dev:s3cret@[example.invalid/team/repo.git"


@pytest.fixture
def r(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, HIST)
    r.write("f.py", ["two"])
    r.commit("edit")
    r.desc = tmp_path / "description"
    r.desc.write_text(DECL)
    return r


def check_pr(r):
    code, out = r.cli("check-pr", "--base", "main", "--topic", "topic", "--declare-from", str(r.desc),
                      "--author", "Dev")
    return code, json.loads(out)


def test_check_pr_reports_a_bad_remote(r):
    r.g("remote", "add", "origin", BAD)
    r.g("update-ref", "refs/remotes/origin/main", "main")
    code, result = check_pr(r)
    assert (code, result["protection"]["status"]) == (2, 2)
    out = json.dumps(result)
    assert "https://[example.invalid/team/repo.git isn't valid" in out and "s3cret" not in out


def test_lint_reports_a_bad_remote(r):
    r.g("remote", "add", "origin", BAD)
    code, out = r.cli("lint", "--base", "main", "--declare-from", str(r.desc), "--author", "Dev")
    assert code == 2 and "git remote set-url" in out and "s3cret" not in out and "Traceback" not in out, out


def test_guide_warns_of_a_bad_remote(r):
    r.g("remote", "add", "origin", BAD)
    code, out = r.cli("guide", "--role", "dev", "--base", "main")
    assert code == 0 and "isn't valid" in out and "Gate unresolved" in out and "s3cret" not in out, out


def test_pr_body_falls_back(r):
    r.g("remote", "add", "origin", BAD)
    code, out = r.cli("pr-body")
    assert code == 0 and "isn't valid" in out and "AI-Generation:" in out and "s3cret" not in out, out


def test_a_url_the_parser_quotes_shows_no_password():
    with pytest.raises(prbody.BadRemote) as e:
        prbody.repository_of("https://dev:s3cret@exa℀mple.invalid/team/repo.git")
    assert "s3cret" not in str(e.value)
    assert prbody.shown_url("https://dev:s3@cret@example.invalid/x") == "https://example.invalid/x"


@pytest.mark.parametrize("url,expected", [
    ("https://gitlab.example.invalid/first/subgroup/project.git", ("gitlab.example.invalid", "first/subgroup", "project")),
    ("https://gitlab.example.invalid/second/subgroup/project.git", ("gitlab.example.invalid", "second/subgroup", "project")),
    ("git@gitlab.example.invalid:a/b/c/project.git", ("gitlab.example.invalid", "a/b/c", "project")),
    ("https://github.com/o/r.git", ("github.com", "o", "r")),
    ("http://127.0.0.1:3000/o/r", ("github.com", "o", "r")),
    ("http://127.0.0.1:3000/git/o/r", None),  # a proxy's path can hold more than the namespace
    ("/srv/repos/r", None),
])
def test_the_identity_keeps_the_namespace(url, expected):
    assert prbody.identity_of(url) == expected


def test_the_lookup_still_uses_the_last_two_parts():
    assert prbody.repository_of("http://127.0.0.1:3000/git/o/r.git") == ("github.com", "o", "r")


def test_check_pr_tells_namespaces_apart(r):
    r.g("remote", "add", "origin", "https://gitlab.example.invalid/first/subgroup/project.git")
    r.g("update-ref", "refs/remotes/origin/main", "main")
    first = check_pr(r)[1]["comparison"]["repository"]
    r.g("remote", "set-url", "origin", "https://gitlab.example.invalid/second/subgroup/project.git")
    second = check_pr(r)[1]["comparison"]["repository"]
    assert first == ["gitlab.example.invalid", "first/subgroup", "project"]
    assert second == ["gitlab.example.invalid", "second/subgroup", "project"]
