"""A committed file that git can't read is an unusable input (exit code 2) and is named (0.66.1)."""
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
