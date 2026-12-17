"""A further review of a change rewrites the branch's records only when every entry it keeps reads as before (0.59.0);
otherwise it writes nothing. Reproduction of GPT Astra's sixth finding of the review of 0.58.0."""
import pytest

from aisignoff.config import parse_record_file
from aisignoff.history import entry_identity
from test_review_018 import no_ci  # noqa: F401
from test_review_059_report_key import verdict
from test_split_checks import proposal


@pytest.fixture
def r(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, g="one")
    r.write("f.py", ["edited"])
    r.write("g", ["edited"])
    r.commit("edit two files")
    return r


def table(r, path, reviewer='"Nova"', header="[[attestations]]"):
    return (f'{header}\ncommit = "self"\npath = "{path}"\nblob = "{r.g("rev-parse", f"HEAD:{path}")}"\n'
            f'AI-Review = "A1"\nAI-Reviewed-by = {reviewer}\nAI-Review-Findings = "none"\n')


def reviewed(r, text):
    """Both files reviewed in one record with the content TEXT, then another edit of f.py."""
    (r.d / "reviews").mkdir(exist_ok=True)
    (r.d / "reviews/both.toml").write_bytes(text.encode())
    r.commit("both reviewed")
    assert verdict(r)[0] == 0
    r.write("f.py", ["edited again"])
    r.commit("another edit")


def again(r):
    return r.cli("attest", "--self", str(r.d / "f.py"), "-a", "A1", "--findings", "none", "--ai-reviewed-by", "Nova",
                 "--to", "reviews/recheck.toml")


BRACKET = '"""Nova,\n[effort=high]\n"""'
LAYOUTS = {
    "the removed entry has a line that looks like a table": lambda r: table(r, "f.py", BRACKET) + "\n" + table(r, "g"),
    "a line that looks like an entry": lambda r: (table(r, "f.py", '"""Nova,\n[[attestations]]\n"""') + "\n"
                                                  + table(r, "g")),
    "the kept entry has blank lines in a string": lambda r: (table(r, "f.py") + "\n"
                                                             + table(r, "g", '"""Nova,\n\n\nnew session"""')),
    "an inline array": lambda r: "attestations = [" + ", ".join(
        "{" + ", ".join(table(r, p).splitlines()[1:]) + "}" for p in ("f.py", "g")) + "]\n",
}


@pytest.mark.parametrize("layout", LAYOUTS)
def test_an_ambiguous_record_is_left_as_it_is(r, layout):
    text = LAYOUTS[layout](r)
    reviewed(r, text)
    code, out = again(r)
    assert code == 2 and "reviews/both.toml" in out and "nothing was written: remove them by hand" in out, out
    assert (r.d / "reviews/both.toml").read_bytes() == text.encode()
    assert not (r.d / "reviews/recheck.toml").exists()
    assert r.g("status", "--porcelain") == ""


def test_one_record_that_cant_be_rewritten_stops_the_others_too(r):
    (r.d / "reviews").mkdir()
    (r.d / "reviews/a.toml").write_text(table(r, "f.py") + "\n" + table(r, "g"))
    reviewed(r, table(r, "f.py", BRACKET) + "\n" + table(r, "g"))
    assert again(r)[0] == 2
    assert r.g("status", "--porcelain") == ""


@pytest.mark.parametrize("text", [
    lambda r: table(r, "f.py") + "\n# the second file\n" + table(r, "g"),
    lambda r: table(r, "g", BRACKET) + "\n" + table(r, "f.py"),  # the string is in the entry that stays
    lambda r: (table(r, "f.py") + "\n" + table(r, "g")).replace("\n", "\r\n"),
])
def test_a_plain_record_loses_the_stale_entry_only(r, text):
    reviewed(r, text(r))
    before = parse_record_file((r.d / "reviews/both.toml").read_bytes().decode(), "r")
    code, out = again(r)
    assert code == 0 and "Removed the entries that review nothing" in out, out
    after = parse_record_file((r.d / "reviews/both.toml").read_bytes().decode(), "r")
    assert [entry_identity(a) for a in after] == [entry_identity(a) for a in before if a.path == "g"]
    r.commit("reviewed again")
    assert verdict(r)[0] == 0
