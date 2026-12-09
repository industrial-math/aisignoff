"""Scratch harness (adapted from tests/conformance/runner.py): build a history step by step and print the
per-line levels, reviewers and lint output. Run with the aisignoff venv's python, with -I."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
TOOL = "/workspace/python/aisignoff/.venv/bin/aisignoff"
AXES = ("AI-Generation", "Human-Review", "AI-Review", "Findings")

SIGNOFF = ("version = 4\n[[annotations]]\npath = \"**\"\nAI-Generation = \"G0\"\nHuman-Review = \"H0\"\n"
           "Reviewed-by = \"Jane\"\n[history]\nenabled = true\n")
G3H1A0 = "AI-Generation: G3\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n"
G0H0A0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0\n"
REVIEW_PR = G0H0A0  # a pull request that only adds a record file


def decl(g="G3", h="H1", a="A0", by=None, findings=None):
    s = f"AI-Generation: {g}\n"
    if g != "G0":
        s += "Assisted-by: Claude Opus 6 (Anthropic)\n"
    s += f"Human-Review: {h}\nReviewed-by: Jane\nAI-Review: {a}\n"
    if a != "A0":
        s += f"AI-Reviewed-by: {by or 'GPT Sol 6.2 (OpenAI), reviews/r.md'}\n"
        s += f"AI-Review-Findings: {findings or 'none'}\n"
    return s


def record(entries):
    """entries: list of dicts -> TOML text of a record file."""
    out = []
    for e in entries:
        out.append("[[attestations]]")
        for k, v in e.items():
            out.append(f'{k} = "{v}"')
    return "\n".join(out) + "\n"


class Repo:
    def __init__(self, name: str, branch: str = "main"):
        self.root = HERE / "repos" / name
        if self.root.exists():
            shutil.rmtree(self.root)
        self.root.mkdir(parents=True)
        self.tick = 0
        self.git("init", "-q", "-b", branch)
        self.git("config", "user.name", "Jane")
        self.git("config", "user.email", "jane@example.org")
        self.git("config", "commit.gpgsign", "false")

    def env(self):
        self.tick += 1
        date = f"2026-01-01T00:{self.tick // 60:02d}:{self.tick % 60:02d}Z"
        return {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date, "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1"}

    def git(self, *args, check=True):
        r = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, env=self.env())
        if check and r.returncode:
            raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
        return r.stdout.strip()

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            p.write_bytes(text)
        else:
            p.write_text(text, encoding="utf-8")

    def commit(self, message, subject="change"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", subject + "\n\n" + message)
        return self.git("rev-parse", "HEAD")

    def head(self):
        return self.git("rev-parse", "HEAD")

    def blob(self, rev, path):
        return self.git("rev-parse", f"{rev}:{path}")

    def merge(self, branch, message, subject="Merge pull request #1"):
        self.git("merge", "-q", "--no-ff", "-m", subject + "\n\n" + message, branch)
        return self.head()

    def squash(self, branch, message, subject="Change (#1)"):
        self.git("merge", "-q", "--squash", branch)
        self.git("commit", "-q", "--allow-empty", "-m", subject + "\n\n" + message)
        return self.head()

    def cli(self, *args, cache=False):
        env = {**os.environ}
        env.pop("AISIGNOFF_NO_CACHE", None)
        if not cache:
            env["AISIGNOFF_NO_CACHE"] = "1"
        r = subprocess.run([TOOL, "--root", str(self.root), *args], capture_output=True, text=True, env=env)
        return r.returncode, r.stdout + r.stderr

    def lines(self, *args, key=None):
        code, out = self.cli("report", "--json", *args)
        if code:
            return {"__error__": out}
        data = json.loads(out)
        files = {}
        for f in data["files"]:
            parts = f.get("parts")

            def show(x):
                if key:
                    return "; ".join(x.get(key) or [])
                return " ".join(x[k] or "--" for k in AXES)
            if parts is None:
                files[f["path"]] = [show(f)]
                continue
            levels = [""] * sum(p["lines"] for p in parts)
            for p in parts:
                for a, b in p["runs"]:
                    levels[a - 1:b] = [show(p)] * (b - a + 1)
            files[f["path"]] = levels
        return files

    def show(self, title, *args, paths=None, reviewers=False, lint=True):
        print(f"== {title}")
        files = self.lines(*args)
        if "__error__" in files:
            print("  report error:", files["__error__"][:2000])
            return files
        for p, v in files.items():
            if paths is None or p in paths:
                print(f"  {p}: {v}")
        if reviewers:
            names = self.lines(*args, key="AI-Reviewed-by")
            for p, v in names.items():
                if paths is None or p in paths:
                    print(f"  {p} AI-Reviewed-by: {v}")
        if lint:
            code, out = self.cli("lint", *args)
            print(f"  lint exit {code}")
            for line in out.strip().splitlines()[:12]:
                print("    |", line)
        return files

    def preview(self, title, description, base="main", **kw):
        d = self.root.parent / f"{self.root.name}-desc.md"
        d.write_text(description, encoding="utf-8")
        return self.show(title, "--declare-from", str(d), "--base", base, **kw)
