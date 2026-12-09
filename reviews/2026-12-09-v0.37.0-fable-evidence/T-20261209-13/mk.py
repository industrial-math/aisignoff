"""Scratch-repository helper for the review scripts (no state outside the folder given)."""
import json, os, shutil, subprocess, sys
from pathlib import Path
AIS = "/workspace/python/aisignoff/.venv/bin/aisignoff"
HERE = Path(__file__).parent
DECL = "\n\nAI-Generation: {g}\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: {h}\nReviewed-by: Jane\n"
def decl(g="G3", h="H1"):
    return DECL.format(g=g, h=h) if g != "G0" else f"\n\nAI-Generation: G0\nHuman-Review: {h}\nReviewed-by: Jane\n"
SIGNOFF_H = 'version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\nReviewed-by = "Jane"\n[history]\nenabled = true\n'
SIGNOFF_S = 'version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\nReviewed-by = "Jane"\nAI-Review = "A0"\n'
class Repo:
    def __init__(self, name, git=True):
        self.root = HERE / "repos" / name
        shutil.rmtree(self.root, ignore_errors=True)
        self.root.mkdir(parents=True)
        self.tick = 0
        if git:
            self.git("init", "-q", "-b", "main")
            for k, v in (("user.name", "Jane"), ("user.email", "jane@example.org"), ("commit.gpgsign", "false")):
                self.git("config", k, v)
    def git(self, *a, env=None):
        self.tick += 1
        d = f"2026-01-01T00:{self.tick // 60:02d}:{self.tick % 60:02d}Z"
        e = {**os.environ, "GIT_AUTHOR_DATE": d, "GIT_COMMITTER_DATE": d, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", **(env or {})}
        r = subprocess.run(["git", "-C", str(self.root), *a], capture_output=True, text=True, env=e)
        if r.returncode:
            raise RuntimeError(f"git {a}: {r.stderr}")
        return r.stdout.strip()
    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            p.write_bytes(text)
        else:
            p.write_text(text)
    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")
    def ais(self, *a, env=None, cwd=None, stdin=None, clean_cache_env=True):
        e = {**os.environ, **(env or {})}
        r = subprocess.run([AIS, "--root", str(self.root), *a], capture_output=True, text=True, env=e, cwd=cwd, input=stdin)
        return r.returncode, r.stdout, r.stderr
    def js(self, *a, **k):
        c, o, e = self.ais(*a, **k)
        try:
            return c, json.loads(o), e
        except Exception:
            return c, None, o + e
