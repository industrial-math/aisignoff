"""A reset bounds review-folder replay without changing post-reset review behavior."""
import pytest

from aisignoff.changes import count
from test_ai_reviews_since import A1, D0, TOML, f_py, repo, since  # noqa: F401


def _record(repo, name, finding="minor"):
    repo.write(name, [f'[[attestations]]\ncommit = "{repo.sha}"\n' + A1.format(f=finding)])


def _config(repo, cutoff, extra=""):
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{cutoff}"\n' + extra)


def test_removed_repair_key_is_refused_with_migration_advice(repo):
    _config(repo, repo.old, f'review-dir-at.{repo.old} = "reviews"\n')
    code, out = repo.cli("lint")
    assert code == 2 and "review-dir-at" in out and "migration" in out


def test_reset_skips_unreadable_history_but_not_later_records(repo, tmp_path):
    (repo.d / "SIGNOFF.toml").write_text(TOML + "[broken\n")
    broken = repo.commit("unreadable config\n\n" + D0)
    (repo.d / "SIGNOFF.toml").write_text(TOML)
    cutoff = repo.commit("readable config\n\n" + D0)
    _record(repo, "reviews/new.toml")
    repo.commit("new review\n\n" + D0)
    _config(repo, cutoff)
    assert (f_py(repo)["AI-Review"], f_py(repo)["Findings"]) == ("A1", "F1")
    for args in [("lint",), ("report", "--json"), ("badge", "--commits", "--out", str(tmp_path / "badges")),
                 ("gc", "--dry-run")]:
        code, out = repo.cli(*args)
        assert code == 0, (args, out)
    # Without the reset the malformed history is still an error, not silently ignored.
    (repo.d / "SIGNOFF.toml").write_text(TOML)
    code, out = repo.cli("report", "--json")
    assert code == 2 and broken in out


def test_boundary_preserves_exact_moves_and_records_readded_later(repo):
    cutoff = repo.old
    repo.g("mv", "reviews", "checks")
    _config(repo, cutoff, '[review]\ndir = "checks"\n')
    repo.commit("move old review exactly\n\n" + D0)
    assert (f_py(repo)["AI-Review"], f_py(repo)["Findings"]) == ("A0", "F-")
    (repo.d / "checks/old.toml").unlink()
    repo.commit("delete reset review\n\n" + D0)
    _record(repo, "checks/old.toml", "major")
    repo.commit("record again\n\n" + D0)
    assert (f_py(repo)["AI-Review"], f_py(repo)["Findings"]) == ("A1", "F2")


@pytest.mark.parametrize("at_bad", [True, False])
def test_cutoff_inside_repaired_bad_configuration(repo, at_bad):
    (repo.d / "SIGNOFF.toml").write_text(TOML + "[broken\n")
    bad = repo.commit("unreadable config\n\n" + D0)
    if not at_bad:
        repo.write("more", ["another commit"])
        cutoff = repo.commit("still unreadable\n\n" + D0)
    else:
        cutoff = bad
    (repo.d / "SIGNOFF.toml").write_text(TOML)
    repo.commit("fix config\n\n" + D0)
    _record(repo, "reviews/new.toml")
    repo.commit("new review\n\n" + D0)
    _config(repo, cutoff)
    code, out = repo.cli("report", "--json")
    assert code == 2 and cutoff in out and "later readable ai-reviews-since cutoff" in out


def test_badge_other_history_does_not_apply_unrelated_boundary(repo):
    # The feature branch forks before the cutoff and adds a self review. A requested
    # historical count must find it even though the default branch's cutoff is not
    # on that branch's first-parent history.
    repo.g("switch", "-qc", "topic")
    repo.write("topic.py", ["topic"])
    repo.write("reviews/topic.toml", ['[[attestations]]\ncommit = "self"\npath = "topic.py"\n' + A1.format(f="none")])
    topic = repo.commit("topic\n\n" + D0)
    repo.g("switch", "-q", "main")
    cutoff = repo.commit("later cutoff\n\n" + D0)
    _config(repo, cutoff)
    result = count(repo.d, topic)
    assert result.ai["A1"] == 1


def test_invalid_config_after_cutoff_is_still_an_error(repo):
    cutoff = repo.old
    (repo.d / "SIGNOFF.toml").write_text(TOML + "[broken\n")
    bad = repo.commit("unreadable after reset\n\n" + D0)
    (repo.d / "SIGNOFF.toml").write_text(TOML)
    repo.commit("fix config\n\n" + D0)
    _config(repo, cutoff)
    code, out = repo.cli("report", "--json")
    assert code == 2 and "ai-reviews-since" in out, out


def test_current_cutoff_keeps_reset_review_reset_when_branch_moves_folder(repo, tmp_path):
    # The cutoff is the base itself: there are no post-cutoff replay steps, but
    # the folder and the reset record must still be seeded for a proposed move.
    cutoff = repo.old
    repo.g("switch", "-qc", "move")
    repo.g("mv", "reviews", "checks")
    _config(repo, cutoff, '[review]\ndir = "checks"\n')
    repo.commit("move")
    desc = tmp_path / "desc"
    desc.write_text(D0)
    code, out = repo.cli("lint", "--declare-from", str(desc), "--base", "main", "--allow-protected-change")
    assert code == 0, out
    assert (f_py(repo)["AI-Review"], f_py(repo)["Findings"]) == ("A0", "F-")
