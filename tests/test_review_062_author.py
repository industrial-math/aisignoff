"""check-pr needs the author of the pull request on every host (0.62.0): without one, the rule that a bot names its
responsible person was skipped, so a wrong variable in a CI job changed what is checked."""
import json

import pytest

from test_review_018 import no_ci  # noqa: F401
from test_split_checks import proposal

BODY = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Reviewer\n"


@pytest.fixture
def r(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["two"])
    r.commit("edit")
    (tmp_path / "description").write_text(BODY)
    return r


@pytest.mark.parametrize("host", [None, "github", "gitlab", "forgejo"])
def test_every_host_needs_the_author(r, monkeypatch, host):
    if host:
        monkeypatch.setenv("GIT_HOST", host)

    def check(*author):
        code, out = r.cli("check-pr", "--base", "main", "--topic", "topic", "--declare-from",
                          str(r.d.parent / "description"), *author)
        result = json.loads(out)
        assert code == result["candidate"]["status"]
        return (code, result["protection"]["status"]), result["candidate"]["output"]

    for author in ((), ("--author", ""), ("--author", " \t")):
        status, out = check(*author)
        assert status == (2, 2) and "check-pr needs --author" in out, out
    status, out = check("--author", "example[bot]")
    assert status == (1, 0) and "Responsible person" in out, out
    assert check("--author", "Dev")[0] == (0, 0)
