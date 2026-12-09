"""Scratch helper: builds throw-away repositories and prints what aisignoff 0.37.0 says about them."""
import json, os, shutil, subprocess, sys
from pathlib import Path
HERE = Path(__file__).parent
TOOL = "/workspace/python/aisignoff/.venv/bin/aisignoff"
D = "AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"
SIGNOFF = ["version = 4", "[[annotations]]", 'path = "**"', 'AI-Generation = "G0"', 'Human-Review = "H0"',
           'Reviewed-by = "Jane"', "[history]", "enabled = true"]
def rec(level="A2", findings="none", commit="self", by=None, path=None, blob=None):
    by = by or ("GPT Sol 6.2 (OpenAI), https://example.org/r" if level != "A1" else "GPT Sol 6.2 (OpenAI), new session")
    out = ["[[attestations]]"]
    if commit: out.append(f'commit = "{commit}"')
    if path: out.append(f'path = "{path}"')
    if blob: out.append(f'blob = "{blob}"')
    out += [f'AI-Review = "{level}"', f'AI-Reviewed-by = "{by}"']
    if findings: out.append(f'AI-Review-Findings = "{findings}"')
    return out
class Repo:
    def __init__(self, name, land="merge", signoff=SIGNOFF):
        self.root = HERE / "repos" / name
        shutil.rmtree(self.root, ignore_errors=True)
        self.root.mkdir(parents=True)
        self.land, self.tick = land, 0
        self.git("init", "-q", "-b", "main")
        for k, v in (("user.name", "Jane"), ("user.email", "jane@example.org"), ("commit.gpgsign", "false")):
            self.git("config", k, v)
        if signoff:
            self.write({"SIGNOFF.toml": signoff})
    def env(self):
        self.tick += 1
        d = f"2026-01-01T00:{self.tick // 60:02d}:{self.tick % 60:02d}Z"
        return {**os.environ, "GIT_AUTHOR_DATE": d, "GIT_COMMITTER_DATE": d, "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1", "AISIGNOFF_NO_CACHE": "1"}
    def git(self, *a, ok=True):
        r = subprocess.run(["git", "-C", str(self.root), *a], capture_output=True, text=True, env=self.env())
        if r.returncode and ok:
            raise SystemExit(f"git {' '.join(a)}: {r.stderr}")
        return r.stdout.strip()
    def write(self, files):
        for p, lines in files.items():
            f = self.root / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("".join(l + "\n" for l in lines) if isinstance(lines, list) else lines)
    def commit(self, msg="work"):
        self.git("add", "-A"); self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")
    def branch(self, n): self.git("switch", "-q", "-c", n)
    def switch(self, n): self.git("switch", "-q", n)
    def land_pr(self, branch, msg="Change (#1)\n\n" + D):
        self.switch("main")
        if self.land == "squash":
            self.git("merge", "-q", "--squash", branch); self.git("commit", "-q", "--allow-empty", "-m", msg)
        else:
            self.git("merge", "-q", "--no-ff", "-m", msg, branch)
        return self.git("rev-parse", "HEAD")
    def cli(self, *a):
        r = subprocess.run([TOOL, "--root", str(self.root), *a], capture_output=True, text=True, env=self.env())
        return r.returncode, r.stdout + r.stderr
    def pre(self, desc=D, extra=()):
        f = HERE / "repos" / (self.root.name + "-desc.md"); f.write_text(desc)
        return ("--declare-from", str(f), "--author", "Jane", "--base", "main", *extra)
    def levels(self, args=(), names=False):
        code, out = self.cli("report", "--json", *args)
        if code: return f"report exited {code}: {out}"
        res = {}
        for f in json.loads(out)["files"]:
            parts = f.get("parts")
            show = lambda x: " ".join(x[k] or "--" for k in ("AI-Generation", "Human-Review", "AI-Review", "Findings")) + \
                (" [" + "; ".join(x.get("AI-Reviewed-by") or []) + "]" if names else "")
            if parts is None: res[f["path"]] = [show(f)]; continue
            lv = [""] * sum(p["lines"] for p in parts)
            for p in parts:
                for a, b in p["runs"]: lv[a - 1:b] = [show(p)] * (b - a + 1)
            res[f["path"]] = lv
        return res
    def show(self, title, args=(), names=False, only=None):
        print(f"--- {title}")
        lv = self.levels(args, names)
        if isinstance(lv, str): print("   ", lv.strip()[:600])
        else:
            for p, l in lv.items():
                if only is None or p in only: print(f"    {p}: {l}")
        code, out = self.cli("lint", *args)
        marks = [l for l in out.splitlines() if l[:1] in "✗!"]
        print(f"    lint exit {code}" + "".join("\n      " + m[:330] for m in marks))
