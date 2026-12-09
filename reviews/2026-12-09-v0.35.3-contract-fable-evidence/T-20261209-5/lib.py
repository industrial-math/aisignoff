"""Helpers: build scratch git repositories and run aisignoff."""
import json, os, shutil, subprocess, sys
from pathlib import Path
AIS = "/workspace/python/aisignoff/.venv/bin/aisignoff"
BASE = Path("/tmp/contract-review/T-20261209-5/repos")
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
ENV["AISIGNOFF_NO_CACHE"] = "1"

def git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=ENV)
    if check and r.returncode:
        raise RuntimeError(f"git {args}: {r.stderr}")
    return r.stdout.strip()

def new_repo(name):
    repo = BASE / name
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Jane")
    git(repo, "config", "user.email", "jane@example.org")
    git(repo, "config", "commit.gpgsign", "false")
    return repo

def write(repo, files):
    for path, content in files.items():
        p = repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, tuple) and content[0] == "symlink":
            if p.is_symlink() or p.exists():
                p.unlink()
            os.symlink(content[1], p)
        elif isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content)

def commit(repo, msg, files=None, author=None):
    if files:
        write(repo, files)
    git(repo, "add", "-A")
    args = ["commit", "-q", "--allow-empty", "-m", msg]
    if author:
        args += ["--author", author]
    git(repo, *args)
    return git(repo, "rev-parse", "HEAD")

def run(repo, *args, stdin=None):
    r = subprocess.run([AIS, "--root", str(repo), *args], capture_output=True, text=True, env=ENV, cwd=str(repo), input=stdin)
    return r.returncode, r.stdout, r.stderr

def show(repo, *args, stdin=None):
    code, out, err = run(repo, *args, stdin=stdin)
    print(f"$ aisignoff {' '.join(args)}   -> exit {code}")
    if out.strip():
        print(out.rstrip())
    if err.strip():
        print("[stderr] " + err.rstrip())
    return code, out, err
