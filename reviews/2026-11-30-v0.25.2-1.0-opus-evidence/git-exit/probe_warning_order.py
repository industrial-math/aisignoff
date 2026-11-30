#!/usr/bin/env python3
"""Contract 2.2 probe (number of processors) and 2.4 (same input, same result): is the order of lint's warnings
stable from run to run?

usage: probe_warning_order.py /path/to/aisignoff [runs]

History: 16 files, each changed by its own merge commit that declares nothing but has a declared commit
inside it (each gives the warning "... is a merge that declares nothing ..."). The files are resolved in a
thread pool and the warnings are collected in the order the threads reach the commits. Runs `lint` N times
(default 30), also pinned to one CPU with taskset if available, and prints PASS if every output is identical.
"""
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

AIS = sys.argv[1]
RUNS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
BASE = Path("/tmp/aisignoff-review/git-exit/order")
shutil.rmtree(BASE, ignore_errors=True)
REPO = BASE / "repo"
REPO.mkdir(parents=True)
(BASE / "gitconfig").write_text("")
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITHUB_", "AISIGNOFF_"))}
ENV.update(GIT_CONFIG_GLOBAL=str(BASE / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", LC_ALL="C.UTF-8", AISIGNOFF_NO_CACHE="1",
           GIT_AUTHOR_NAME="Dev", GIT_AUTHOR_EMAIL="d@x", GIT_COMMITTER_NAME="Dev", GIT_COMMITTER_EMAIL="d@x")
DECL = ("AI-Generation: G2\nHuman-Review: H2\nAI-Review: A0\nAssisted-by: Claude Opus 5.5 (Anthropic)\n"
        "Reviewed-by: Dev\n")


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], check=True, capture_output=True, env=ENV).stdout.decode()


git("init", "-q", "-b", "main")
(REPO / "SIGNOFF.toml").write_text('''version = 4

[history]
enabled = true
default-branch = "main"

[[annotations]]
path = "**"
AI-Generation = "G3"
Human-Review = "H1"
AI-Review = "A0"
Assisted-by = ["Claude Opus 5.5 (Anthropic)"]
Reviewed-by = ["Dev"]
''')
N = 16
for i in range(N):
    (REPO / f"f{i:02}.txt").write_text("".join(f"line {k}\n" for k in range(200)))
git("add", "-A")
git("commit", "-q", "-m", "init\n\n" + DECL)
for i in range(N):
    git("switch", "-q", "-c", f"b{i}")
    (REPO / f"f{i:02}.txt").write_text("".join(f"line {k}{' edited' if k % 7 == 0 else ''}\n" for k in range(200)))
    git("commit", "-qam", f"edit {i}\n\n" + DECL)
    git("switch", "-q", "main")
    git("merge", "-q", "--no-ff", f"b{i}", "-m", f"Merge branch 'b{i}'")


def outputs(prefix):
    seen = Counter()
    for _ in range(RUNS):
        r = subprocess.run([*prefix, AIS, "lint"], cwd=REPO, env=ENV, capture_output=True, text=True)
        seen[(r.returncode, r.stdout, r.stderr)] += 1
    return seen


print(f"INFO  os.cpu_count() = {os.cpu_count()}")
for label, prefix in (("all CPUs", []), ("taskset -c 0 (one CPU)", ["taskset", "-c", "0"])):
    if prefix and shutil.which("taskset") is None:
        print(f"SKIP  {label}: taskset not installed")
        continue
    seen = outputs(prefix)
    if len(seen) == 1:
        print(f"PASS  {label}: {RUNS} runs of lint, one output")
    else:
        print(f"FAIL  {label}: {RUNS} runs of lint gave {len(seen)} different outputs (contract 2.4)")
        for (code, out, err), n in seen.most_common(3):
            order = [line.split("commit ")[1][:7] for line in (out + err).splitlines() if "merge that declares nothing" in line]
            print(f"        {n}x exit {code}: warning order {' '.join(order)}")
