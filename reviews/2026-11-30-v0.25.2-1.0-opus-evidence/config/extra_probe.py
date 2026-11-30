#!/usr/bin/env python3
"""Probe: review-folder inputs (contract 2.1 inputs are files git doesn't ignore; 4.4.1/4.4.2).
Usage: python3 extra_probe.py /path/to/aisignoff"""
import json, os, shutil, subprocess, sys
from pathlib import Path

A = sys.argv[1]
BASE = Path(__file__).resolve().parent / "extra"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@b",
           GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@b")
S = ('version = 4\n{extra}\n[history]\ndefault-branch = "main"\n\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\n'
     'Human-Review = "H2"\nAI-Review = "A0"\nReviewed-by = "J"\n')


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], env=ENV, capture_output=True, text=True, check=True).stdout.strip()


def blob(t):
    return subprocess.run(["git", "hash-object", "--stdin"], input=t, capture_output=True, text=True, check=True).stdout.strip()


REC = ('[[attestations]]\npath = "a.py"\nblob = "' + blob("x\n") + '"\nAI-Review = "A3"\n'
       'AI-Reviewed-by = "GPT Sol (OpenAI), https://example.org/r"\nAI-Review-Findings = "critical"\n')


def setup(name, extra=""):
    d = BASE / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    git(d, "init", "-q", "-b", "main")
    (d / "a.py").write_text("x\n")
    (d / "SIGNOFF.toml").write_text(S.format(extra=extra))
    return d


def a_py(d):
    r = subprocess.run([A, "--root", str(d), "report", "--files", "--json"], env=ENV, capture_output=True, text=True)
    if r.returncode:
        return f"exit {r.returncode}: {(r.stdout + r.stderr).strip()[:160]}"
    f = next(f for f in json.loads(r.stdout)["files"] if f["path"] == "a.py")
    return f"AI-Review={f['AI-Review']} Findings={f['Findings']}"


# 1. a record file that git ignores
d = setup("ignored-record")
(d / ".gitignore").write_text("reviews/local.toml\n")
git(d, "add", "-A"); git(d, "commit", "-qm", "c1")
(d / "reviews").mkdir()
(d / "reviews/local.toml").write_text(REC)
got = a_py(d)
print(f"[{'OK ' if 'A0' in got else 'BAD'}] a git-ignored reviews/local.toml: expected it isn't an input (contract 2.1), a.py AI-Review=A0; observed {got}")

# 2. the review folder is a symlink to another folder
d = setup("symlinked-folder")
(d / "notes").mkdir()
(d / "notes/r.toml").write_text(REC)
os.symlink("notes", d / "reviews")
git(d, "add", "-A"); git(d, "commit", "-qm", "c1")
got = a_py(d)
print(f"[{'OK ' if 'A0' in got else 'BAD'}] reviews -> notes/ (symlinked folder; edits to notes/ never touch reviews/): expected not read as the review folder (or refused); observed a.py {got}")

# 3. [review] dir = "."
d = setup("dir-dot", extra='\n[review]\ndir = "."\n')
(d / "pyproject.toml").write_text('[project]\nname = "x"\n')
git(d, "add", "-A"); git(d, "commit", "-qm", "c1")
r = subprocess.run([A, "--root", str(d), "lint"], env=ENV, capture_output=True, text=True)
print(f"[INFO] [review] dir = \".\": exit {r.returncode}: {(r.stdout + r.stderr).strip().splitlines()[-1][:200]}")
d = setup("dir-dotslash", extra='\n[review]\ndir = "./"\n')
(d / "reviews").mkdir()
(d / "reviews/r.toml").write_text(REC)
git(d, "add", "-A"); git(d, "commit", "-qm", "c1")
got = a_py(d)
print(f"[INFO] [review] dir = \"./\" (normalised to \"\", i.e. no review folder): a.py {got}")
