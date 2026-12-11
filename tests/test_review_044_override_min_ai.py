"""Files under an override and min-ai (0.44.0, GPT Sol's third finding of the review of 0.43.0): a file under
precedence = "override" is exempt from min-ai, since the override declares it A0 as a whole (contract 5, step 1) and no
review can meet a minimum on it. attest --self without paths leaves it out and says so; named, it is refused as
before."""
import pytest

from test_reviews_0331 import D0, desc, repo  # noqa: F401


def check(repo, tmp_path, text):
    return repo.cli("lint", "--declare-from", desc(tmp_path, text), "--base", "main")


OVERRIDE = '''
[[annotations]]
path = "generated.txt"
precedence = "override"
AI-Generation = "G0"
Human-Review = "H1"
Reviewed-by = "Jane"
'''
MIN_AI = '''version = 1
inherit = false

[[develop]]
path = "**"

[[review]]
path = "**"
min-ai = "A1"
'''
D2 = "AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"
AI = ["-a", "A1", "--findings", "none", "--ai-reviewed-by", "Claude Opus 6 (Anthropic), new session"]


@pytest.fixture
def overridden(repo):
    (repo.d / "SIGNOFF.toml").write_text((repo.d / "SIGNOFF.toml").read_text() + OVERRIDE)
    repo.write(".github/aisignoff-gate.toml", [MIN_AI])
    repo.write("generated.txt", ["base"])
    repo.write("source.txt", ["base"])
    repo.commit("override\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    return repo


def test_a_file_under_an_override_is_exempt_from_min_ai(overridden, tmp_path):
    overridden.write("generated.txt", ["regenerated"])
    overridden.commit("regenerate")
    code, out = check(overridden, tmp_path, D2)
    assert code == 0, out


def test_attest_self_leaves_it_out_and_says_so(overridden, tmp_path):
    overridden.write("generated.txt", ["regenerated"])
    overridden.write("source.txt", ["edited"])
    overridden.commit("both")
    code, out = overridden.cli("attest", "--self", *AI, "--to", "reviews/r.toml")
    assert code == 0 and "Left out generated.txt" in out, out
    text = (overridden.d / "reviews" / "r.toml").read_text()
    assert 'path = "source.txt"' in text and "generated.txt" not in text
    overridden.commit("record")
    code, out = check(overridden, tmp_path, D2)
    assert code == 0, out


def test_attest_self_with_only_override_files_records_nothing(overridden):
    overridden.write("generated.txt", ["regenerated"])
    overridden.commit("regenerate")
    code, out = overridden.cli("attest", "--self", *AI, "--to", "reviews/r.toml")
    assert code == 2 and "nothing to record" in out, out
    code, out = overridden.cli("attest", "--self", "generated.txt", *AI, "--to", "reviews/r.toml")
    assert code == 2 and 'precedence = "override"' in out, out


def test_the_other_files_still_need_their_review(overridden, tmp_path):
    overridden.write("generated.txt", ["regenerated"])
    overridden.write("source.txt", ["edited"])
    overridden.commit("both")
    code, out = check(overridden, tmp_path, D2)
    assert code == 1 and "the gate needs at least A1 for source.txt" in out and "for generated.txt" not in out, out
