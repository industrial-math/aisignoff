"""A change of scope or attribution may travel with the code it exempts (since 0.61.0), and Protection reports it."""
import pytest

from pr_check import check_pr, protected
from test_review_044_override_min_ai import MIN_AI, OVERRIDE
from test_reviews_0331 import D0, TOML, desc, repo  # noqa: F401


def allowed(repo, tmp_path):
    return check_pr(repo, desc(tmp_path))


def test_protection_reports_a_whitespace_attribution_change(repo, tmp_path):
    repo.write("SIGNOFF.toml", [TOML + "ignore-whitespace = false"])
    repo.write(".github/aisignoff-gate.toml", [MIN_AI])
    repo.write("a.py", ["one word"])
    repo.commit("establish whitespace rules\n\n" + D0)
    repo.g("switch", "-qc", "topic")
    repo.write("a.py", ["one  word"])
    repo.commit("whitespace edit")
    code, out = allowed(repo, tmp_path)
    assert code == 1 and "the gate needs at least A1 for a.py" in out, out
    repo.write("SIGNOFF.toml", [TOML])
    repo.commit("change attribution")
    assert protected(repo, desc(tmp_path)) == (0, 1, ["SIGNOFF.toml"])


@pytest.mark.parametrize("kind", ["new config", "enable history", "disable folder", "enable folder"])
def test_mode_and_folder_changes_may_come_with_code(repo, tmp_path, kind):
    static = TOML[:TOML.index("[history]")] + 'AI-Review = "A0"\n'
    old, new = {
        "new config": (None, TOML),
        "enable history": (static, TOML),
        "disable folder": (TOML, TOML + '[review]\ndir = ""\n'),
        "enable folder": (TOML + '[review]\ndir = ""\n', TOML),
    }[kind]
    if old is None:
        repo.g("rm", "-q", "SIGNOFF.toml")
    else:
        repo.write("SIGNOFF.toml", [old])
    repo.commit("target settings\n\n" + D0)
    repo.g("switch", "-qc", "maintenance")
    repo.write("SIGNOFF.toml", [new])
    repo.commit("maintenance")
    code, out = allowed(repo, tmp_path)
    assert code == 0, out
    repo.write("a.py", ["unrelated"])
    repo.commit("code edit")
    assert protected(repo, desc(tmp_path)) == (0, 1, ["SIGNOFF.toml"])


def test_new_self_on_override_is_refused_but_the_landed_entry_stays(repo, tmp_path):
    repo.write("SIGNOFF.toml", [TOML + OVERRIDE])
    repo.write("generated.txt", ["base"])
    repo.commit("override\n\n" + D0)
    repo.g("switch", "-qc", "topic")
    repo.write("generated.txt", ["generated"])
    repo.commit("regenerate")
    code, out = repo.cli("attest", "--self", "generated.txt", "-a", "A1", "--findings", "none",
                         "--ai-reviewed-by", "Reviewer")
    assert code == 2 and 'precedence = "override"' in out, out
    blob = repo.g("rev-parse", "HEAD:generated.txt")
    repo.write("reviews/r.toml", ["[[attestations]]", 'commit = "self"', 'path = "generated.txt"', f'blob = "{blob}"',
                                 'AI-Review = "A1"', 'AI-Reviewed-by = "Reviewer"', 'AI-Review-Findings = "none"'])
    repo.commit("proposed review")
    code, out = allowed(repo, tmp_path)
    assert code == 1 and "holds at A0" in out, out
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "land independently", "-m", D0, "topic")
    assert repo.cli("lint")[0] == 0
    assert (repo.d / "reviews/r.toml").is_file()
