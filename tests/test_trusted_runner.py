"""Exercise the runnable advisory integration with local Git and mock host I/O."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
from aisignoff import __version__

HERE = Path(__file__).parents[1] / "examples/github"
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("trusted_runner", HERE / "trusted_runner.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


@pytest.mark.parametrize("mutate_body,history,event,object_format", [
    (False, False, "valid", "sha1"), (True, False, "valid", "sha1"),
    (False, True, "valid", "sha1"), (False, False, "shared", "sha1"),
    (False, False, "malformed", "sha1"), (False, True, "valid", "sha256"),
    (False, True, "mixed", "sha256"), (False, True, "abbreviated", "sha256"),
    (False, True, "listing_mixed", "sha256"), (False, True, "both_truncated", "sha256"),
])
def test_runner_real_evaluator_local_git_and_mock_github(tmp_path, monkeypatch, mutate_body, history, event, object_format):
    import os
    repo = tmp_path / "remote"
    repo.mkdir()
    env = dict(os.environ, GIT_AUTHOR_NAME="Jane", GIT_COMMITTER_NAME="Jane",
               GIT_AUTHOR_EMAIL="j@example.org", GIT_COMMITTER_EMAIL="j@example.org")
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True).stdout.strip()
    git("init", f"--object-format={object_format}", "-qb", "main")
    (repo / "SIGNOFF.toml").write_text('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Jane"\nAI-Review = "A0"\n')
    if history:
        (repo / "SIGNOFF.toml").write_text('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Jane"\n[history]\nenabled = true\ndefault-branch = "main"\n')
        (repo / ".github").mkdir()
        (repo / ".github/aisignoff-gate.toml").write_text('version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\nmin-ai = "A0"\n')
    (repo / "file").write_text("before\n")
    git("add", ".")
    git("commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    git("switch", "-qc", "topic")
    (repo / "file").write_text("after\n")
    git("add", ".")
    git("commit", "-qm", "change")
    topic = git("rev-parse", "HEAD")
    git("update-ref", "refs/pull/1/head", topic)
    pr = dict(number=1, state="open", body="AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n",
              base=dict(ref="main", sha=base, repo=dict(full_name="owner/repo")),
              head=dict(sha=topic), user=dict(login="Jane"))
    if event == "mixed":
        pr["base"]["sha"] = base[:40]
    elif event == "abbreviated":
        pr["head"]["sha"] = topic[:39]
    elif event == "both_truncated":
        pr["base"]["sha"], pr["head"]["sha"] = base[:40], topic[:40]
    original = runner.run
    status = []
    reads = 0
    def fake_run(args, **kw):
        nonlocal reads
        if args[0] == "gh":
            if args[-1].endswith("/pulls/1"):
                reads += 1
                if mutate_body and reads == 3:
                    pr["body"] += "changed"
            listing = ([pr, dict(number=2, head=dict(sha=topic))] if event == "shared" else
                       [pr, {"number": True}] if event == "malformed" else
                       [pr, dict(number=2, head=dict(sha=topic[:40]))] if event == "listing_mixed" else [pr])
            value = [listing] if "--slurp" in args else pr if args[-1].endswith("/pulls/1") else {"default_branch": "main", "full_name": "owner/repo"}
            return json.dumps(value).encode()
        if "clone" in args:
            args = list(args)
            args[-2] = str(repo)
            out = original(args, **kw)
            original(["git", "remote", "set-url", "origin", "https://github.com/owner/repo.git"], cwd=args[-1], env=kw["env"])
            return out
        if "fetch" in args:
            args = list(args)
            args[args.index("origin")] = str(repo)
            return original(args, **kw)
        return original(args, **kw)
    monkeypatch.setenv("AISIGNOFF_READ_TOKEN", "test-read-token")
    monkeypatch.setenv("GH_TOKEN", "test-write-token")
    monkeypatch.setattr(runner, "run", fake_run)
    monkeypatch.setattr(runner.GhStatusHost, "post", lambda self, gen, sha, context, state, description: status.append((context, state)))
    evaluator = Path(sys.executable).parent / "aisignoff"
    monkeypatch.setattr(sys, "argv", ["trusted_runner", "--repository", "owner/repo", "--pr", "1", "--evaluator", str(evaluator),
                                     "--version", __version__, "--lock-dir", str(tmp_path), "--publish-advisory"])
    if event != "valid":
        with pytest.raises(ValueError):
            runner.main()
        assert not status
    elif mutate_body:
        with pytest.raises(ValueError, match="changed"):
            runner.main()
        assert not status
    else:
        runner.main()
        assert [s for _, s in status] == ["pending", "pending", "success", "success"]


def test_runner_refuses_without_opt_in(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["trusted_runner", "--repository", "owner/repo", "--pr", "1", "--evaluator", sys.executable,
                                     "--version", __version__, "--lock-dir", str(tmp_path)])
    with pytest.raises(SystemExit):
        runner.main()


@pytest.mark.parametrize("path", ["", ":/usr/bin", "/usr/bin:", "/usr/bin:relative"])
def test_runner_rejects_untrusted_search_path(monkeypatch, tmp_path, path, capsys):
    monkeypatch.setenv("PATH", path)
    monkeypatch.setattr(sys, "argv", ["trusted_runner", "--repository", "owner/repo", "--pr", "1", "--evaluator", sys.executable,
                                     "--version", __version__, "--lock-dir", str(tmp_path), "--publish-advisory"])
    with pytest.raises(SystemExit):
        runner.main()
    assert "PATH must contain only nonempty absolute directories" in capsys.readouterr().err


def test_runner_does_not_accept_abbreviated_opt_in(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(sys, "argv", ["trusted_runner", "--repository", "owner/repo", "--pr", "1", "--evaluator", sys.executable,
                                     "--version", __version__, "--lock-dir", str(tmp_path), "--publish"])
    with pytest.raises(SystemExit):
        runner.main()
    assert "unrecognized arguments: --publish" in capsys.readouterr().err
