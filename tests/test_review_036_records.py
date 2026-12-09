"""The review of the draft 1.0 contract at 0.35.3 (reviews/2026-12-09-v0.35.3-contract-fable.md), the records part:
full commit hashes wherever one is stored (finding 5), key lines next to ticked boxes (3), history mode without a work
tree under lint --strict (4), file names under a file system encoding that isn't UTF-8 (16), a record file that isn't
UTF-8 deleted by a pull request (18), and a NUL in a string of SIGNOFF.toml (19)."""
import pytest

from aisignoff.config import ConfigError, load
from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401


@pytest.fixture
def repo(tmp_path):
    d = tmp_path / "repo"
    d.mkdir()
    return Repo(d)


# ---------------------------------------------------------------- 5. full hashes
@pytest.mark.parametrize("entry", [
    '[[commits]]\ncommit = "{c}"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n',
    '[[attestations]]\ncommit = "{c}"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n',
    '[history]\nenabled = true\nai-reviews-since = "{c}"\n',
    '[history]\nenabled = true\nrequire-trailers-since = "{c}"\n',
])
def test_an_abbreviated_hash_in_signoff_toml_names_the_full_one(repo, entry):
    sha = repo.g("rev-parse", "HEAD")
    text = HIST.replace('[history]\nenabled = true\ndefault-branch = "main"\n', "") + entry.format(c=sha[:9])
    if "[history]" not in entry:
        text += '[history]\nenabled = true\n'
    (repo.d / "SIGNOFF.toml").write_text(text)
    with pytest.raises(ConfigError, match=f'= "{sha[:9]}" is abbreviated: a full commit hash is required .*'
                                          f"git rev-parse {sha[:9]}.*here that is {sha}"):
        load(repo.d)
    code, out = repo.cli("lint")
    assert code == 2 and sha in out and "Traceback" not in out, out
    (repo.d / "SIGNOFF.toml").write_text(text.replace(sha[:9], sha))
    load(repo.d)


def test_an_abbreviated_hash_in_a_record_file_stops_every_command(repo, tmp_path):
    sha = repo.g("rev-parse", "HEAD")
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/r.toml", ["[[attestations]]", f'commit = "{sha[:7]}"', 'AI-Review = "A2"',
                                  'AI-Reviewed-by = "GPT Sol 6 (OpenAI), reviews/r.md"', 'AI-Review-Findings = "none"'])
    repo.commit("review")
    for args in (("lint",), ("report", "--json"), ("badge", "--out", str(tmp_path / "b"))):
        code, out = repo.cli(*args)
        assert code == 2 and f"reviews/r.toml [[attestations]] entry 1: 'commit' = \"{sha[:7]}\" is abbreviated" in out \
            and f"here that is {sha}" in out, out


def test_a_hash_that_no_commit_starts_with_names_none(repo):
    (repo.d / "SIGNOFF.toml").write_text(HIST + '\n[[commits]]\ncommit = "0000000"\nHuman-Review = "H2"\n'
                                                'Reviewed-by = "Jane"\n')
    code, out = repo.cli("lint")
    assert code == 2 and "is abbreviated" in out and "here that is" not in out, out


def test_the_commands_write_the_full_hash(repo):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\n" + DECL)
    code, out = repo.cli("correct", sha[:7], "-H", "H2", "--reviewed-by", "Jane")
    assert code == 0, out
    assert f'commit = "{sha}"' in (repo.d / "SIGNOFF.toml").read_text()
    assert repo.cli("lint")[0] == 0
