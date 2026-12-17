"""A network URL without a host names no repository, so it is an input error like one that can't be parsed (0.60.0).
It was read as a local path, and the organisation's default was skipped without a word."""
import json

import pytest

from aisignoff import prbody
from test_review_018 import no_ci  # noqa: F401
from test_review_057_remote import check_pr, r  # noqa: F401

BAD = "https://dev:s3cret@/team/repo.git"


@pytest.mark.parametrize("url", ["https:///github.com/group/project.git", "http:///o/r", "ssh:///o/r.git",
                                 "HTTPS:///o/r", "https://:8080/o/r", "ssh://git@/o/r.git", "https://", BAD])
def test_a_network_url_needs_a_host(url):
    for read in (prbody.repository_of, prbody.identity_of, prbody.owner_of):
        with pytest.raises(prbody.BadRemote, match="names no host") as e:
            read(url)
        assert "s3cret" not in str(e.value)


@pytest.mark.parametrize("url", ["", "/srv/repos/r", "../other/repo", "file:///srv/repos/r.git", "file://host/srv/r",
                                 "https://github.com/", "C:/repos/team/r"])
def test_other_remotes_stay_as_they_were(url):
    expected = ("c", "repos", "team/r") if url.startswith("C:") else None
    assert (prbody.repository_of(url) is None) == (expected is None)


@pytest.mark.parametrize("url", [BAD, "https:///github.com/group/project.git"])
def test_every_check_stops(r, url):
    r.g("remote", "add", "origin", url)
    r.g("update-ref", "refs/remotes/origin/main", "main")
    code, result = check_pr(r)
    out = json.dumps(result)
    assert (code, result["protection"]["status"]) == (2, 2) and "names no host" in out and "s3cret" not in out, out
    code, out = r.cli("lint", "--base", "main", "--declare-from", str(r.desc), "--author", "Dev")
    assert code == 2 and "git remote set-url" in out and "s3cret" not in out, out


def test_guide_and_pr_body_say_so(r):
    r.g("remote", "add", "origin", BAD)
    code, out = r.cli("guide", "--role", "dev", "--base", "main")
    assert code == 0 and "names no host" in out and "Gate unresolved" in out and "s3cret" not in out, out
    code, out = r.cli("pr-body")
    assert code == 0 and "names no host" in out and "AI-Generation:" in out and "s3cret" not in out, out


@pytest.mark.parametrize("remote", [None, "file", "path"])
def test_a_local_remote_still_has_no_organisation(r, tmp_path, remote):
    if remote:
        r.g("remote", "add", "origin", {"file": f"file://{tmp_path}/o/r.git", "path": str(tmp_path / "o/r")}[remote])
        r.g("update-ref", "refs/remotes/origin/main", "main")
    code, result = check_pr(r)
    assert code == 0 and result["comparison"]["repository"] is None
