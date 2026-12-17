"""Two messages of the history (0.66.1): a committed file that git can't read is an unusable input (exit code 2), and a
base that a declaration can't start from is named as diff's argument, not as an option that doesn't exist."""
import json

from aisignoff import cli
from test_review_018 import DECL, no_ci  # noqa: F401
from test_split_checks import proposal


def test_a_committed_file_that_git_cannot_read_is_named(tmp_path, monkeypatch, capsys):
    r = proposal(tmp_path, monkeypatch, **{"lost\n.py": "landed"})
    r.write("f.py", ["two"])
    r.commit("edit")
    blob = r.g("rev-parse", "HEAD:lost\n.py")
    opened = cli._open_candidate

    def lose(*args):
        # the checkout of the proposal needs the file too, so its object goes missing after that
        (r.d / ".git/objects" / blob[:2] / blob[2:]).unlink()
        return opened(*args)
    monkeypatch.setattr(cli, "_open_candidate", lose)  # so in this process, unlike r.cli
    (tmp_path / "description").write_text(DECL)
    code = cli.main(["--root", str(r.d), "check-pr", "--base", "main", "--topic", "topic",
                     "--declare-from", str(tmp_path / "description"), "--author", "Dev"])
    out = capsys.readouterr().out
    assert code == 2, out
    assert "can't read the committed file lost\\n.py" in json.loads(out)["candidate"]["output"], out


def test_a_stacked_base_that_landed_by_a_merge_is_named_as_diffs_base(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("parent.py", ["parent"])
    parent = r.commit("parent")
    r.g("switch", "-qc", "child")
    r.write("child.py", ["child"])
    r.commit("child")
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--no-ff", "-m", "land the parent\n\n" + DECL, "topic")
    r.g("switch", "-q", "child")
    (tmp_path / "description").write_text(DECL)
    diff = ("diff", "topic", "--json", "--declare-from", str(tmp_path / "description"))
    code, out = r.cli(*diff)
    problems = json.loads(out)["problems"]
    assert code == 0 and len(problems) == 1, out
    assert problems[0].startswith(f"diff: the base {parent[:7]} is in the default branch only through a merge"), problems
    assert "--" not in problems[0], problems
    r.g("merge", "-q", "-m", "take main in", "main")  # what the message says to do
    code, out = r.cli(*diff)
    assert code == 0 and json.loads(out)["problems"] == [], out
