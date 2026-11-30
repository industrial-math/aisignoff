"""Shared helpers for the aisignoff 0.25.2 line-resolution probes (self-contained, no aisignoff import)."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

BASE_ENV = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
for k in ("GITHUB_REF", "GITHUB_EVENT_PATH", "GITHUB_SHA"):
    BASE_ENV.pop(k, None)

CONFIG = """version = 4
[history]
enabled = true
{history}
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "File Level"
AI-Review = "A0"
{extra}
"""

DECL = {
    "G0H1": "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Rev One\nAI-Review: A0",
    "G0H2": "AI-Generation: G0\nHuman-Review: H2\nReviewed-by: Rev One\nAI-Review: A0",
    "G2H1A1": ("AI-Generation: G2\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Rev One\n"
               "AI-Review: A1\nAI-Reviewed-by: Claude Opus (Anthropic), new session\nAI-Review-Findings: minor"),
    "G1H1A2": ("AI-Generation: G1\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Rev One\n"
               "AI-Review: A2\nAI-Reviewed-by: GPT Sol (OpenAI), https://example.invalid/r\nAI-Review-Findings: major"),
    "G3H1A0": "AI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Rev One\nAI-Review: A0",
    "G3": "AI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)",
    "G1": "AI-Generation: G1\nAssisted-by: Claude Opus (Anthropic)",
    "none": "",
}


class Repo:
    def __init__(self, tool, history="", extra="", env=None):
        self.tool = tool
        self.dir = tempfile.TemporaryDirectory(prefix="aisignoff-probe-")
        self.root = Path(self.dir.name) / "repo"
        self.root.mkdir()
        self.env = {**BASE_ENV, "AISIGNOFF_NO_CACHE": "1", **(env or {})}
        self.git("init", "-qb", "main")
        self.git("config", "user.name", "Rev One")
        self.git("config", "user.email", "rev@example.invalid")
        self.write("SIGNOFF.toml", CONFIG.format(history=history, extra=extra))

    def close(self):
        self.dir.cleanup()

    def run(self, *args, check=True, env=None, stdin=None):
        r = subprocess.run(args, cwd=self.root, env={**self.env, **(env or {})}, text=True,
                           capture_output=True, input=stdin)
        if check and r.returncode not in (0,):
            raise RuntimeError(f"{args} -> {r.returncode}\n{r.stdout}\n{r.stderr}")
        return r

    def git(self, *args, check=True):
        return self.run("git", *args, check=check).stdout.strip()

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            p.write_bytes(text)
        else:
            p.write_text(text, encoding="utf-8")

    def commit(self, subject, decl="none", allow_empty=False):
        self.git("add", "-A")
        body = DECL.get(decl, decl)
        args = ["commit", "-q", "-m", subject] + (["-m", body] if body else [])
        if allow_empty:
            args.append("--allow-empty")
        self.git(*args)
        return self.git("rev-parse", "HEAD")

    def merge(self, branch, decl, ff=False):
        body = DECL.get(decl, decl)
        self.git("merge", "-q", "--no-ff", branch, "-m", f"Merge {branch}", *(["-m", body] if body else []))
        return self.git("rev-parse", "HEAD")

    def squash(self, branch, decl):
        self.git("merge", "-q", "--squash", branch)
        return self.commit(f"Squash {branch}", decl)

    def aisignoff(self, *args, check=False, env=None):
        return self.run(self.tool, *args, check=check, env=env)

    def report(self, *args, env=None):
        r = self.aisignoff("report", "--json", *args, env=env)
        if r.returncode != 0:
            raise RuntimeError(f"report failed {r.returncode}: {r.stderr}")
        return json.loads(r.stdout)

    def lines(self, path, *args, env=None, names=False):
        """Per line: 'G H A F' (and the names with names=True) from report --json parts."""
        data = self.report(*args, env=env)
        return lines_of(data, path, names)


def lines_of(data, path, names=False):
    f = next((f for f in data["files"] if f["path"] == path), None)
    if f is None:
        return None
    if not f.get("parts"):
        return [key(f, names)]
    out = {}
    for p in f["parts"]:
        for a, b in p["runs"]:
            for n in range(a, b + 1):
                out[n] = key(p, names)
    return [out[n] for n in sorted(out)]


def key(p, names=False):
    s = f"{p['AI-Generation']} {p['Human-Review']} {p['AI-Review']} {p['Findings']}"
    if names:
        s += f" [{';'.join(p['Reviewed-by'])}|{';'.join(p['AI-Reviewed-by'])}]"
    if p.get("errors"):
        s += " ERR"
    return s


def show(case, expected, observed):
    ok = "OK  " if expected == observed else "DIFF"
    print(f"{ok} {case}: expected={expected} observed={observed}", flush=True)
    return expected == observed
