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
    captured = capsys.readouterr()
    assert captured.out, captured.err
    out = json.loads(captured.out)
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
    revision = "a" * 40
    def api(host, endpoint, accept="application/vnd.github+json"):
        assert host == "github.com" and endpoint.startswith("repos/fixture/.github/")
        if endpoint.endswith("commits?per_page=1"):
            return json.dumps([{"sha": revision}]).encode()
        assert endpoint.endswith("?ref=" + revision)
        return STRICT.encode()
    with patch.object(prbody, "fetch_github_api", side_effect=api) as fetch:
        assert evaluate(args, capsys) == (1, 0)
    assert fetch.call_count == 3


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
    revision = "a" * 40
    seen = []
    def fetch_api(host, endpoint, accept="application/vnd.github+json"):
        seen.append(endpoint)
        if failure:
            raise failure
        if endpoint.endswith("commits?per_page=1"):
            return json.dumps([{"sha": revision}]).encode()
        assert endpoint.endswith("?ref=" + revision)
        if "/contents/aisignoff/gate.toml?" in endpoint:
            return policy
        return listings.pop(0)

    with patch.object(prbody, "fetch_github_api", side_effect=fetch_api):
        assert evaluate(args, capsys) == (status, 0)
    if gets:
        assert seen[0].endswith("commits?per_page=1")
    else:
        assert not seen



def test_inherited_revision_movement_fails_closed(tmp_path, monkeypatch, capsys):
    r = proposal(tmp_path, monkeypatch)
    r.g("remote", "add", "origin", "https://github.com/fixture/repo.git")
    r.write("f.py", ["changed"])
    r.commit("change")
    args = arguments(r, tmp_path / "description")
    revisions = iter(("a" * 40, "b" * 40))
    def api(host, endpoint, accept="application/vnd.github+json"):
        if endpoint.endswith("commits?per_page=1"):
            return json.dumps([{"sha": next(revisions)}]).encode()
        assert endpoint.endswith("?ref=" + "a" * 40)
        return STRICT.encode()
    with patch.object(prbody, "fetch_github_api", side_effect=api):
        assert evaluate(args, capsys) == (2, 2)


def test_inherited_candidate_ignores_legacy_cache(tmp_path, monkeypatch, capsys):
    r = proposal(tmp_path, monkeypatch)
    r.g("remote", "add", "origin", "https://github.com/fixture/repo.git")
    r.write("f.py", ["changed"])
    r.commit("requires fresh review")
    args = arguments(r, tmp_path / "description")
    def api(host, endpoint, accept="application/vnd.github+json"):
        if endpoint.endswith("commits?per_page=1"):
            return json.dumps([{"sha": "a" * 40}]).encode()
        return STRICT.encode()
    with patch.dict(gate._org_cache, {("github.com", "fixture"): STRICT.replace("A1", "A0")}), \
            patch.object(prbody, "fetch_github_api", side_effect=api):
        assert evaluate(args, capsys) == (1, 0)


def test_clone_remote_lookup_cannot_change_pinned_owner(tmp_path, monkeypatch, capsys):
    r = proposal(tmp_path, monkeypatch)
    r.g("remote", "add", "origin", "https://github.com/fixture/repo.git")
    r.write("f.py", ["changed"])
    r.commit("requires fresh review")
    args = arguments(r, tmp_path / "description")
    def api(host, endpoint, accept="application/vnd.github+json"):
        if endpoint.endswith("commits?per_page=1"):
            return json.dumps([{"sha": "a" * 40}]).encode()
        return STRICT.encode()
    with patch.object(prbody, "remote_url", return_value=None), \
            patch.object(prbody, "fetch_github_api", side_effect=api):
        assert evaluate(args, capsys) == (1, 0)


@pytest.mark.parametrize("when", ["_comparison_identity", "_protected_changes"])
def test_transient_config_read_cannot_make_candidate_green(tmp_path, monkeypatch, capsys, when):
    import inspect
    r = proposal(tmp_path, monkeypatch)
    r.write(CONFIG, [HIST, "# changed"])
    r.commit("change policy")
    sha = r.g("rev-parse", "HEAD:SIGNOFF.toml")
    args = arguments(r, tmp_path / "description")
    original = history._git_bytes
    def read(root, *git_args, **kwargs):
        if git_args == ("cat-file", "blob", sha) and inspect.currentframe().f_back.f_back.f_code.co_name == when:
            return None
        return original(root, *git_args, **kwargs)
    with patch.object(history, "_git_bytes", read):
        candidate, _ = evaluate(args, capsys)
    assert candidate == 2


def test_github_api_pins_host_despite_ambient_gh_host(monkeypatch):
    import subprocess
    monkeypatch.setenv("GH_HOST", "other.example")
    monkeypatch.setattr(prbody.shutil, "which", lambda command: "/bin/gh")
    calls = []
    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, stdout=b"{}", stderr=b"")
    monkeypatch.setattr(prbody.subprocess, "run", run)
    assert prbody.fetch_github_api("github.com", "repos/owner/repo") == b"{}"
    assert calls == [["gh", "api", "--hostname", "github.com", "-H",
                      "Accept: application/vnd.github+json", "repos/owner/repo"]]
