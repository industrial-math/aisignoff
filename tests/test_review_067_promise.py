"""After the promise review (0.67.0).

- An ignore-revs entry naming a landed commit that declares levels is a note: what a landed commit declares is the
  words of history, which lint --strict doesn't judge (contract 10). An entry naming a merge stays a warning: that is
  a fact of git, and removing the entry fixes it.
- attest names a new record file with the UTC date, so the name, and whether an ignore rule matches it, doesn't
  depend on the time zone.
"""
import datetime
import os
import subprocess
import sys

import pytest

from test_review_018 import no_ci  # noqa: F401

DECL = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Reviewer\n"


def run(root, *args, env=None):
    r = subprocess.run([sys.executable, "-m", "aisignoff", *args], cwd=root, capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    return r.returncode, r.stdout, r.stderr


def g(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def history(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    g(root, "init", "-q", "-b", "main")
    g(root, "config", "user.email", "t@example.com")
    g(root, "config", "user.name", "T")
    g(root, "config", "commit.gpgsign", "false")
    (root / "SIGNOFF.toml").write_text('version = 4\n\n[history]\n')
    (root / "f.txt").write_text("one\ntwo\n")
    g(root, "add", "-A")
    g(root, "commit", "-qm", "base\n\n" + DECL)
    return root


def ignore(root, sha):
    (root / ".git-blame-ignore-revs").write_text(sha + "\n")
    g(root, "add", "-A")
    g(root, "commit", "-qm", "ignore it\n\n" + DECL)


@pytest.mark.parametrize("landed", [(), ("--landed",)], ids=["lint", "landed"])
def test_an_ignored_commit_that_declares_levels_is_a_note(history, landed):
    """R5 (Sol, finding 4): lint --landed --strict returned 1 for it."""
    ignore(history, g(history, "rev-parse", "HEAD"))
    code, out, err = run(history, "lint", "--strict", *landed)
    assert code == 0, out + err
    assert "! .git-blame-ignore-revs lists commit" in out and "which declares levels" in out
    assert "✗" not in out


def test_an_ignored_merge_stays_a_warning(history):
    g(history, "switch", "-qc", "side")
    (history / "f.txt").write_text("one\ntwo\nthree\n")
    g(history, "commit", "-qam", "side\n\n" + DECL)
    g(history, "switch", "-q", "main")
    g(history, "merge", "-q", "--no-ff", "-m", "Merge side\n\n" + DECL, "side")
    ignore(history, g(history, "rev-parse", "HEAD"))
    assert run(history, "lint")[0] == 0
    code, out, err = run(history, "lint", "--strict")
    assert code == 1 and "✗ .git-blame-ignore-revs lists commit" in out and "which is a merge" in out, out + err
    assert "declares levels" not in out


# 26 hours apart: their local dates always differ, so at most one of them is UTC's
ZONES = ["UTC+12", "UTC-14"]


@pytest.mark.parametrize("zone", ZONES)
def test_attest_names_the_record_with_the_utc_date(history, zone):
    """R5 (Astra, S2): the name used the local date, so an ignore rule could match it in one zone and not another."""
    before = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    code, out, err = run(history, "attest", "f.txt", "-a", "A1", "--findings", "none", "--ai-reviewed-by", "Model A",
                         env={"TZ": zone})
    after = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    assert code == 0, out + err
    names = [p.name for p in (history / "reviews").glob("*.toml")]
    assert len(names) == 1 and names[0][:10] in (before, after), names


def test_an_ignore_rule_for_the_date_matches_in_every_zone(history):
    """The reproduction of S2: an ignore rule for today's (UTC) names refuses the record in both zones alike."""
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    (history / ".gitignore").write_text(f"reviews/{today}*\n")
    g(history, "add", "-A")
    g(history, "commit", "-qm", "ignore\n\n" + DECL)
    if datetime.datetime.now(datetime.timezone.utc).date().isoformat() != today:
        pytest.skip("the UTC date changed while the test ran")
    for zone in ZONES:
        code, out, err = run(history, "attest", "f.txt", "-a", "A1", "--findings", "none", "--ai-reviewed-by",
                             "Model A", env={"TZ": zone})
        assert code == 2 and "git ignores" in err, (zone, out + err)
