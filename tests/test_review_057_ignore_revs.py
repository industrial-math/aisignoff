"""A blame ignore entry that a change puts into effect names a commit that has landed (0.57.0, contract 5.1): on the
pinned target's first-parent chain. The commits of the change itself are gone after a squash merge."""
import json

import pytest

from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import CONFIG, STATIC, proposal

FILE = ".git-blame-ignore-revs"
REFUSED = "isn't a commit of the default branch's first-parent history"


def check(r):
    """Candidate, which the binding lint with the maintainer's permission agrees with on this rule."""
    desc = r.d.parent / "description"
    desc.write_text(DECL)
    args = ("--base", "main", "--declare-from", str(desc), "--author", "Dev")
    code, out = r.cli("check-pr", "--topic", "topic", *args)
    text = json.loads(out)["candidate"]["output"]
    legacy, shown = r.cli("lint", *args, "--allow-protected-change")
    assert (REFUSED in shown) == (REFUSED in text) and (legacy == 1 or REFUSED not in text), shown
    return code, text


def land(r, squash=True):
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--squash" if squash else "--no-ff", "topic", *(() if squash else ("-m", "land\n\n" + DECL)))
    if squash:
        r.commit("land\n\n" + DECL)
    r.g("branch", "-D", "topic")
    r.g("switch", "-qc", "topic")
    return r.g("rev-parse", "main")


def test_a_commit_of_the_change_itself_is_refused(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["one "])
    formatting = r.commit("format")
    r.write(FILE, [formatting])
    r.commit("ignore the formatting")
    code, out = check(r)
    assert code == 1 and REFUSED in out and formatting[:12] in out and "follow-up" in out, out


def test_the_landed_commit_is_accepted_in_a_follow_up(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["one "])
    r.commit("format")
    landed = land(r)
    r.write(FILE, ["# the formatting", landed.upper()])
    r.commit("ignore the formatting")
    code, out = check(r)
    assert code == 0, out


def test_a_commit_inside_a_merged_branch_is_refused(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["one "])
    inner = r.commit("format")
    merge = land(r, squash=False)
    r.write(FILE, [inner])
    r.commit("ignore the side commit")
    code, out = check(r)
    assert code == 1 and REFUSED in out, out
    r.write(FILE, [merge])
    r.commit("ignore the merge")
    assert REFUSED not in check(r)[1]


def listed_on_main(tmp_path, monkeypatch):
    """A list that landed with the hash of a side commit, as 0.56 let it."""
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["one "])
    side = r.commit("format")
    r.write(FILE, [side])
    r.commit("ignore")
    land(r, squash=False)
    return r, side


def test_an_existing_list_stays_readable(tmp_path, monkeypatch):
    r, side = listed_on_main(tmp_path, monkeypatch)
    r.write("f.py", ["two"])
    r.commit("edit")
    code, out = check(r)
    assert code == 0, out
    assert r.cli("lint")[0] == 0
    r.write(FILE, ["# a comment", side])
    r.commit("comment")
    assert check(r)[0] == 0


def test_another_file_with_the_same_entries_changes_nothing(tmp_path, monkeypatch):
    r, side = listed_on_main(tmp_path, monkeypatch)
    r.write(CONFIG, [HIST.replace('"main"', '"main"\nignore-revs-file = "other-revs"')])
    r.g("mv", FILE, "other-revs")
    r.commit("rename the list")
    code, out = check(r)
    assert code == 0, out


def test_selecting_a_file_puts_its_entries_into_effect(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["one "])
    side = r.commit("format")
    r.write("other-revs", [side])
    r.commit("a list that nothing reads yet")
    land(r, squash=False)
    r.write(CONFIG, [HIST.replace('"main"', '"main"\nignore-revs-file = "other-revs"')])
    r.commit("select it")
    code, out = check(r)
    assert code == 1 and "other-revs lists" in out and REFUSED in out, out


@pytest.mark.parametrize("landed", [False, True])
def test_adopting_history_puts_the_list_into_effect(tmp_path, monkeypatch, landed):
    r = proposal(tmp_path, monkeypatch, STATIC)
    r.write("f.py", ["one "])
    side = r.commit("format")
    merge = land(r, squash=False)
    r.g("switch", "-q", "main")
    r.write(FILE, [merge if landed else side])
    r.commit("a list for git blame only")
    r.g("switch", "-q", "topic")
    r.g("merge", "-q", "--ff-only", "main")
    r.write(CONFIG, [HIST])
    r.commit("adopt history")
    code, out = check(r)
    assert (REFUSED in out) == (not landed), out
    assert code == int(not landed), out
