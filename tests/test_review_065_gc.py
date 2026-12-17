"""gc deletes the tables of the entries that cover no line, and leaves every other byte of SIGNOFF.toml (0.65.0)."""
import tomllib

import pytest

from aisignoff.cli import _only_removed
from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401

FOLDER = "reviews\n\n\nfolder"
SETTINGS = HIST + '\n\n\n# the folder\n[review]\ndir = """' + FOLDER + '"""\n'


def attest_g(tmp_path, config, who="alice"):
    """A project whose only human attestation is of g, which is gone."""
    d = tmp_path / "project"
    d.mkdir()
    r = Repo(d, config)
    r.write("f", ["one"])
    r.write("g", ["old"])
    r.commit("first\n\n" + DECL)
    code, out = r.cli("attest", "g", "-H", "H2", "--reviewed-by", who)
    assert code == 0, out
    return r


def delete_g(r):
    r.g("rm", "-q", "g")
    r.commit("second\n\n" + DECL)
    assert r.cli("lint")[0] == 0


def test_a_string_over_several_lines_keeps_its_blank_lines(tmp_path):
    """The name of the review folder lost a line, and with it the critical finding on f."""
    r = attest_g(tmp_path, SETTINGS)
    code, out = r.cli("attest", "f", "-a", "A1", "--findings", "critical", "--ai-reviewed-by", "Nova", "--to",
                      FOLDER + "/check.toml")
    assert code == 0, out
    delete_g(r)
    assert set(r.findings("f").values()) == {"critical"}
    code, out = r.cli("gc")
    assert code == 0 and "deleted SIGNOFF.toml [[attestations]] entry 1 (g" in out, out
    left = (r.d / "SIGNOFF.toml").read_text()
    assert left.rstrip("\n") == SETTINGS.rstrip("\n") and tomllib.loads(left) == tomllib.loads(SETTINGS)
    assert set(r.findings("f").values()) == {"critical"}


def test_the_lines_of_the_next_table_stay(tmp_path):
    """A table runs to the next header, or to the comment right above it."""
    r = attest_g(tmp_path, HIST)
    delete_g(r)
    more = '\n\n\n# two\n\n\n\n# the folder\n[review]\ndir = "reviews"\n\n\n'
    with (r.d / "SIGNOFF.toml").open("a") as fh:
        fh.write(more)
    r.commit("settings\n\n" + DECL)
    before = (r.d / "SIGNOFF.toml").read_text()
    assert r.cli("gc")[0] == 0
    after = (r.d / "SIGNOFF.toml").read_text()
    assert after == before[:before.index("[[attestations]]")] + '# the folder\n[review]\ndir = "reviews"\n\n\n'


def test_a_table_that_cant_be_cut_out_alone_stops_it(tmp_path):
    """A line of the entry's own text looks like the next table."""
    r = attest_g(tmp_path, HIST)
    path = r.d / "SIGNOFF.toml"
    path.write_text(path.read_text().replace('"alice"', '"""alice\n[QA]"""'))
    delete_g(r)
    before = path.read_bytes()
    for args in (["gc", "--dry-run"], ["gc"]):
        code, out = r.cli(*args)
        assert code == 1 and "nothing was deleted" in out and "[[attestations]] entry 1 (g" in out, out
        assert path.read_bytes() == before


ENTRIES = 'version = 4\n[review]\ndir = "a"\n[[commits]]\ncommit = "1"\n[[commits]]\ncommit = "2"\n'


@pytest.mark.parametrize("after,only", [
    (ENTRIES.replace('[[commits]]\ncommit = "1"\n', ""), True),
    (ENTRIES.replace('[[commits]]\ncommit = "2"\n', ""), False),  # the wrong entry
    (ENTRIES.replace('[[commits]]\ncommit = "1"\n', "").replace('"a"', '"b"'), False),  # a setting
    (ENTRIES.replace('[[commits]]\ncommit = "1"\n', "").replace('[review]\ndir = "a"\n', ""), False),
    (ENTRIES, False), ("version = ", False)])
def test_what_is_compared(after, only):
    assert _only_removed(ENTRIES, after, {"commits": {1}}) is only
