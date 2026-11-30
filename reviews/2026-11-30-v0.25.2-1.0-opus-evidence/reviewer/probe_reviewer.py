"""Reviewer's own probes of aisignoff 0.25.2: pr-body with a template that isn't UTF-8, and
badge --commits with an A2 that names no reviewer.

Usage: python3 probe_reviewer.py /path/to/aisignoff
Each case runs in a new scratch repository under a temporary folder, with the cache off."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AISIGNOFF = sys.argv[1]
ENV = {**os.environ, "AISIGNOFF_NO_CACHE": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def run(cmd, cwd, stdin=None):
    return subprocess.run(cmd, cwd=cwd, env=ENV, input=stdin, capture_output=True, text=True)


def repo(tmp: Path) -> Path:
    run(["git", "init", "-q", "-b", "main"], tmp)
    run(["git", "config", "user.name", "T"], tmp)
    run(["git", "config", "user.email", "t@example.org"], tmp)
    return tmp


def commit(r: Path, message: str):
    with open(r / "f", "a") as fh:
        fh.write(message.splitlines()[0] + "\n")
    run(["git", "add", "f"], r)
    run(["git", "commit", "-q", "-F", "-"], r, stdin=message)


def report(name, expected, observed, ok):
    print(f"{'PASS' if ok else 'FAIL'}  {name}\n      expected: {expected}\n      observed: {observed}")


with tempfile.TemporaryDirectory() as t:
    # 1. pr-body: a repository template in Latin-1
    (Path(t) / "prbody").mkdir()
    r = repo(Path(t) / "prbody")
    (r / ".github").mkdir()
    (r / ".github" / "pull_request_template.md").write_bytes(b"caf\xe9 **G0**\n")
    p = run([AISIGNOFF, "pr-body", "--offline"], r)
    report("pr-body, template not UTF-8", "exit 2 with a message (contract 6.2: a file that can't be read)",
           f"exit {p.returncode}, traceback: {'Traceback' in p.stderr}", p.returncode == 2 and "Traceback" not in p.stderr)

    # 2. badge --commits: A2 without AI-Reviewed-by and without a findings line
    (Path(t) / "badge").mkdir()
    r = repo(Path(t) / "badge")
    commit(r, "a\n\nAI-Generation: G2\nHuman-Review: H1\nReviewed-by: T\nAI-Review: A0\nAssisted-by: Claude Opus 5.5 (Anthropic)\n")
    commit(r, "b\n\nAI-Generation: G2\nHuman-Review: H1\nReviewed-by: T\nAI-Review: A2\nAssisted-by: Claude Opus 5.5 (Anthropic)\n")
    p = run([AISIGNOFF, "badge", "--commits", "--out", "out"], r)
    msg = json.loads((r / "out" / "ai-review.json").read_text())["message"] if p.returncode == 0 else p.stderr
    desc = Path(t) / "d.md"
    desc.write_text("AI-Generation: G2\nHuman-Review: H1\nReviewed-by: T\nAI-Review: A2\nAssisted-by: Claude Opus 5.5 (Anthropic)\n")
    (Path(t) / "lintrepo").mkdir()
    lr = repo(Path(t) / "lintrepo")
    (lr / "SIGNOFF.toml").write_text('version = 4\n[history]\nenabled = true\n')
    commit(lr, "c\n\nAI-Generation: G0\nHuman-Review: H0\nReviewed-by: T\nAI-Review: A0\n")
    run(["git", "add", "SIGNOFF.toml"], lr)
    run(["git", "commit", "-q", "-m", "cfg", "-m", "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: T\nAI-Review: A0"], lr)
    run(["git", "checkout", "-q", "-b", "pr"], lr)
    commit(lr, "d\n\n")
    lp = run([AISIGNOFF, "lint", "--declare-from", str(desc)], lr)
    a2_rejected = "A2 needs AI-Reviewed-by" in lp.stdout + lp.stderr
    report("badge --commits, A2 that names no reviewer",
           "not counted as A2 (lint rejects the same declaration: 'A2 needs AI-Reviewed-by')",
           f"badge '{msg}'; lint of the same description exit {lp.returncode}, rejects A2: {a2_rejected}",
           "A2" not in msg)
