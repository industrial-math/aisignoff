"""badge --commits finds the ignore file that SIGNOFF.toml names in every locale, as lint does (0.65.0)."""
import pytest

from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401
from test_review_060_locale import ASCII, UTF8, run

NAME = "révisions"
CONFIG = HIST.replace("[history]\n", f'[history]\nignore-revs-file = "{NAME}"\n')


@pytest.fixture
def repo(tmp_path):
    d = tmp_path / "project"
    d.mkdir()
    r = Repo(d)
    r.write("f.py", ["one"])
    r.write("SIGNOFF.toml", [CONFIG])
    r.write(NAME, ["# none"])
    r.commit("settings\n\n" + DECL)
    return r


def badges(r, locale):
    code, out, err = run(r.d, locale, "badge", "--commits", "--out", str(r.d.parent / "badges"))
    return code, out + err, {p.name: p.read_text() for p in (r.d.parent / "badges").glob("*")}


def test_the_badges_are_the_same_in_every_locale(repo):
    assert run(repo.d, ASCII, "lint", "--landed")[0] == 0
    wanted = badges(repo, UTF8)
    assert wanted[0] == 0 and len(wanted[2]) == 3, wanted
    code, text, found = badges(repo, ASCII)
    assert (code, found) == (0, wanted[2]), text


@pytest.mark.parametrize("locale", [ASCII, UTF8], ids=["C", "UTF-8"])
@pytest.mark.parametrize("link", [False, True])
def test_a_missing_file_and_a_link_stop_it(repo, locale, link):
    (repo.d / NAME).unlink()
    if link:
        (repo.d / NAME).symlink_to("f.py")
    code, text, found = badges(repo, locale)
    assert code == 2 and not found and ("is a symbolic link" if link else "does not exist") in text, text
