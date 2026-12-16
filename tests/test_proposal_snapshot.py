"""Bounded checks of local snapshot consistency, remote resolution and required reads."""
import json
from unittest.mock import patch

import pytest

from aisignoff import cli, gate, history, prbody, review_history
from test_split_checks import CONFIG, DECL, GATE, HIST, STATIC, STRICT, check, proposal
from test_review_018 import no_ci  # noqa: F401


def arguments(r, desc):
    desc.write_text(DECL)
    return ["--root", str(r.d), "check-pr", "--base", r.g("rev-parse","main"),
            "--topic", r.g("rev-parse","topic"), "--landing-branch", "main",
            "--declare-from", str(desc), "--author", "Dev"]


def evaluate(args, capsys):
    status = cli.main(args)
    out = json.loads(capsys.readouterr().out)
    assert status == out["candidate"]["status"]
    return status, out["protection"]["status"]


@pytest.mark.parametrize("event", ["head_roundtrip", "target_advances"])
def test_changed_during_run(tmp_path, monkeypatch, capsys, event):
    r = proposal(tmp_path, monkeypatch, **{GATE: STRICT})
    base = r.g("rev-parse", "main")
    r.g("update-ref", "refs/remotes/origin/main", base)
    r.write("f.py", ["changed"])
    r.commit("requires fresh A1")
    r.g("switch", "-qc", "other", "main")
    other = r.commit("empty unrelated change")
    r.g("switch", "-q", "topic")
    args = arguments(r, tmp_path / "description")
    assert evaluate(args, capsys) == (1, 0)
    original = cli.cmd_lint

    def in_progress(*a, **kw):
        if event == "head_roundtrip":
            r.g("switch", "-q", "other")
            result = original(*a, **kw)
            r.g("switch", "-q", "topic")
        else:
            result = original(*a, **kw)
            r.g("update-ref", "refs/remotes/origin/main", other)
        return result

    with patch.object(cli, "cmd_lint", in_progress):
        pair = evaluate(args, capsys)
    assert pair == ((1, 0) if event == "head_roundtrip" else (2, 2))


@pytest.mark.parametrize("name", ["origin", "upstream", "alias", "redirect"])
def test_remote(tmp_path, monkeypatch, capsys, name):
    r = proposal(tmp_path, monkeypatch)
    if name == "alias":
        r.g("config", "url.https://github.com/.insteadOf", "fixture-alias:")
        r.g("remote", "add", "origin", "fixture-alias:fixture/repo.git")
    else:
        r.g("remote", "add", "origin" if name == "redirect" else name, "https://github.com/fixture/repo.git")
    assert gate._org_where(r.d) == ("github.com", "fixture")
    r.write("f.py", ["changed"])
    r.commit("requires fresh A1")
    args = arguments(r, tmp_path / "description")
    if name == "redirect":
        monkeypatch.setenv("GIT_DIR", str(tmp_path / "absent"))
    with patch.object(prbody, "fetch_github", return_value=STRICT.encode()) as fetch:
        assert evaluate(args, capsys) == (1, 0)
    assert fetch.call_count == 1
    assert fetch.call_args[0][0:2] == ("github.com", "fixture/.github")


@pytest.mark.parametrize("what", ["folder", "record"])
def test_git_read_failure(tmp_path, monkeypatch, capsys, what):
    if what == "folder":
        r = proposal(tmp_path, monkeypatch, STATIC)
        r.write(CONFIG, [HIST])
        r.write("reviews/r.toml", ['[[attestations]]', 'commit = "self"', 'path = "f.py"',
                                  'AI-Review = "A1"', 'AI-Reviewed-by = "Reviewer"',
                                  'AI-Review-Findings = "none"'])
        r.write("f.py", ["new"])
        module = review_history
    else:
        r = proposal(tmp_path, monkeypatch)
        r.write("reviews/bad.toml", ["[broken"])
        module = history
    r.commit("invalid record")
    args = arguments(r, tmp_path / "description")
    assert evaluate(args, capsys) == ((1, 1) if what == "folder" else (2, 0))
    original = module._git

    def transient(root, *args, **kw):
        folder_lookup = args[:2] == ("show", "HEAD:./SIGNOFF.toml")
        record_lookup = args[0] == "ls-tree" and args[-1] == "./reviews/"
        if (what == "folder" and folder_lookup) or (what == "record" and record_lookup):
            if kw.get("check", True):
                raise history.HistoryError("transient read error")
            return None
        return original(root, *args, **kw)

    with patch.object(module, "_git", transient):
        assert evaluate(args, capsys) == (2, int(what == "folder"))


def test_activehost(tmp_path, monkeypatch):
    cfg = HIST + '[review]\ndir = ".github/workflows"\n'
    r = proposal(tmp_path, monkeypatch, cfg)
    r.write(".github/workflows/ci.yml", ["name: pilot"])
    r.commit("change selected host workflow")
    check(r, (1, 1), body="")


def test_nested_symlink(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write("pkg/SIGNOFF.toml", [HIST])
    r.write("pkg/f", ["file"])
    r.write("other/file", ["data"])
    r.commit("nested\n\n" + DECL)
    r.g("switch", "-q", "topic")
    r.g("merge", "--ff-only", "main")
    r.g("rm", "-r", "pkg")
    (r.d / "pkg").symlink_to("other")
    r.commit("replace directory")
    args = arguments(r, tmp_path / "description")
    rc, out = r.cli("--root", "pkg", *args[2:])
    assert rc == json.loads(out)["protection"]["status"] == 2


@pytest.mark.parametrize("scenario,status,gets,metadata", [
    ("verified_absent", 0, 1, 1),
    ("empty_directory", 0, 1, 2),
    ("inaccessible_directory", 2, 1, 2),
    ("malformed_json", 2, 1, 1),
    ("malformed_listing", 2, 1, 1),
    ("malformed_entry", 2, 1, 1),
    ("unexpected_gate", 2, 1, 2),
    ("truncated", 2, 1, 1),
    ("required_absent", 1, 1, 1),
    ("inaccessible", 2, 1, 1),
    ("credentials_missing", 2, 1, 0),
    ("outage", 2, 1, 0),
    ("broken", 2, 1, 0),
    ("standalone", 0, 0, 0),
    ("inactive", 0, 0, 0),
])
def test_inherited(tmp_path, monkeypatch, capsys, scenario, status, gets, metadata):
    settings = {}
    if scenario == "standalone":
        settings[GATE] = STRICT.replace("A1", "A0")
    if scenario == "required_absent":
        settings[GATE] = STRICT.replace("A1", "A0").replace("false", '"required"')
    r = proposal(tmp_path, monkeypatch, STATIC if scenario == "inactive" else HIST, **settings)
    host = "forgejo.example" if scenario == "credentials_missing" else "github.com"
    r.g("remote", "add", "origin", f"https://{host}/fixture/repo.git")
    r.write("f.py", ["changed"])
    r.commit("test inherited policy")
    args = arguments(r, tmp_path / "description")
    policy = b"[broken" if scenario == "broken" else None
    failure = {"credentials_missing": prbody.NotSignedIn("no credentials"),
               "outage": prbody.Unreachable("failed to connect")}.get(scenario)
    root = b'[{"name":"aisignoff","type":"dir"}]'
    child = b'[{"name":"gate.toml","type":"file"}]'
    listings = {
        "empty_directory": [root, b"[]"],
        "inaccessible_directory": [root, None],
        "malformed_json": [b"["],
        "malformed_listing": [b"{}"],
        "malformed_entry": [b"[null, {}]"],
        "unexpected_gate": [root, child],
        "truncated": [json.dumps([{"name": str(i)} for i in range(1000)]).encode()],
        "inaccessible": [None],
    }.get(scenario, [b"[]"])
    with patch.object(prbody, "fetch_github", return_value=policy, side_effect=failure) as fetch, \
            patch.object(prbody, "fetch_github_api", side_effect=listings) as api:
        assert evaluate(args, capsys) == (status, 0)
    assert fetch.call_count == gets
    assert api.call_count == metadata
    if metadata:
        assert api.call_args_list[0].args[1] == "repos/fixture/.github/contents"
    if metadata == 2:
        assert api.call_args_list[1].args[1] == "repos/fixture/.github/contents/aisignoff"
