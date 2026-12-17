"""attest --self writes one record in every locale (0.61.0): the names that git gives stay as they are, and a name from
the command line is brought into that form. A C locale without UTF-8 mode ended in a traceback before."""
import pytest

from test_review_060_locale import ASCII, UTF8, project, run
from test_review_018 import no_ci  # noqa: F401

A1 = ("attest", "--self", "-a", "A1", "--ai-reviewed-by", "Reviewer", "--findings", "none")


@pytest.mark.parametrize("where", [{}, {"top": "dépôt", "below": "prüfung"}], ids=["root", "both"])
@pytest.mark.parametrize("more", [(), ("naïve.txt",), ("tëst",), ("--finding", "major=naïve.txt"),
                                  ("--report", "reviews/prüfbericht.md"), ("--to", "reviews/größe.toml")],
                         ids=["all", "file", "folder", "finding", "report", "to"])
def test_both_locales_write_one_record(tmp_path, where, more):
    r = project(tmp_path, reviewed="old", **where)
    (r.root / "tëst").mkdir()
    (r.root / "tëst/ä.txt").write_text("new\n")
    (r.root / "reviews/prüfbericht.md").write_text("report\n")
    r.commit("a folder")
    results = []
    for locale in (UTF8, ASCII):
        # the branch's café.toml names old content: its two entries go as far as this call records the files
        code, out, err = run(r.root, locale, *A1, *more)
        assert code == 0, (out + err)[-3000:]
        r.g("add", "-A")
        results.append((out, r.g("diff", "--cached")))
        r.g("reset", "-q", "--hard")
    assert results[0] == results[1]
    assert "naïve.txt" in results[0][1] or "tëst/ä.txt" in results[0][1]


@pytest.mark.parametrize("state", ["modified", "staged", "untracked"])
def test_both_locales_refuse_what_is_not_committed(tmp_path, state):
    r = project(tmp_path)
    name = "neu é.txt" if state == "untracked" else "naïve.txt"
    (r.root / name).write_text("uncommitted\n")
    if state == "staged":
        r.g("add", "-A")
    results = [run(r.root, locale, *A1, name) for locale in (UTF8, ASCII)]
    assert results[0] == results[1]
    assert results[0][0] == 2 and f"{name} isn't committed as it is" in results[0][2], results
