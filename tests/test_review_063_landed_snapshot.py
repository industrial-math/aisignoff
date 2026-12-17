"""A pull request that records a review of a whole file names content that has landed (0.63.0, contract 4.4.8 and 5.3):
a record of content nobody merged would cover the change that brings it later."""
import json

import pytest

from pr_check import check_pr
from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal

REVIEW = ("-a", "A2", "--ai-reviewed-by", "GPT Sol 6 (OpenAI)", "--report", "https://example.org/review",
          "--findings", "none")


def checked(r, body=""):
    description = r.d.parent / "description"
    description.write_text(body)
    return check_pr(r, description)


def land(r, message):
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--no-ff", "topic", "-m", message)
    r.g("branch", "-D", "topic")
    r.g("switch", "-qc", "topic")


def test_a_review_of_content_that_never_landed_is_refused(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["future"])
    assert r.cli("attest", "f.py", *REVIEW)[0] == 0
    assert r.cli("lint")[0] == 0  # the file has it, uncommitted
    r.g("restore", "f.py")
    r.commit("review")
    code, out = checked(r)
    assert code == 1 and "has no snapshot in the file's first-parent sequence" in out, out
    assert r.cli("lint")[0] == 1


def test_one_that_landed_is_read_as_before(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["future"])
    assert r.cli("attest", "f.py", *REVIEW)[0] == 0
    r.g("restore", "f.py")
    r.commit("review")
    land(r, "past the check")
    code, out = r.cli("lint")
    assert code == 0 and "counts for no line" in out, out
    r.write("f.py", ["future"])
    r.commit("edit")
    code, out = checked(r, DECL)
    assert code == 0, out
    land(r, "edit\n\n" + DECL)
    code, out = r.cli("report", "--json")
    assert {f["path"]: f["AI-Review"] for f in json.loads(out)["files"]}["f.py"] == "A2"


@pytest.mark.parametrize("now", ["edited", "deleted"])
def test_an_older_landed_snapshot_is_enough(tmp_path, monkeypatch, now):
    """Also where none of its lines is left."""
    r = proposal(tmp_path, monkeypatch, **{"g.py": "other"})
    old = r.g("rev-parse", "main")
    r.write("f.py", ["two"])
    r.commit("edit")
    land(r, "edit\n\n" + DECL)
    assert r.cli("attest", "f.py", "--at", old, *REVIEW, "--to", "reviews/old.toml")[0] == 0
    if now == "deleted":
        r.g("stash", "-q", "-u")
        r.g("rm", "-q", "f.py")
        r.commit("delete")
        land(r, "delete\n\n" + DECL)
        r.g("stash", "pop", "-q")
    r.commit("review of the first version")
    code, out = checked(r)
    if now == "edited":
        assert code == 0, out
    else:  # the name is no file any more, so the entry binds to none
        assert code == 1 and "has no bound snapshot" in out, out


def test_content_of_another_file_is_refused(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{"g.py": "other"})
    assert r.cli("attest", "f.py", *REVIEW, "--to", "reviews/one.toml")[0] == 0
    record = r.d / "reviews/one.toml"
    record.write_text(record.read_text().replace(r.g("rev-parse", "HEAD:f.py"), r.g("rev-parse", "HEAD:g.py")))
    r.commit("review")
    code, out = checked(r)
    assert code == 1 and "has no snapshot" in out, out
