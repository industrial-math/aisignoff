#!/usr/bin/env python3
"""Compare the pre-merge and landed owners of 180 short text edits."""
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

TOOL = "/workspace/python/aisignoff/.venv/bin/aisignoff"
scratch = Path(__file__).resolve().parent
env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHON_CPU_COUNT": "2"}
for name in ("GITHUB_REF", "GITHUB_EVENT_PATH"):
    env.pop(name, None)
area = Path(tempfile.mkdtemp(prefix="text-preview.", dir=scratch))
repo = area / "repo"
repo.mkdir()

def git(*args):
    return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True).strip()

def report(*args):
    output = subprocess.check_output([TOOL, "report", "--json", *args], cwd=repo, env=env)
    resolved = {}
    for file in json.loads(output)["files"]:
        levels = {}
        for part in file["parts"]:
            for start, end in part["runs"]:
                for line in range(start, end + 1):
                    levels[line] = part["AI-Generation"]
        resolved[file["path"]] = levels
    return resolved

git("init", "-q", "-b", "main")
git("config", "--local", "user.name", "Reviewer")
git("config", "--local", "user.email", "reviewer@example.invalid")
git("config", "--local", "commit.gpgsign", "false")
(repo / "SIGNOFF.toml").write_text(
    'version = 4\n[history]\ndefault-branch = "main"\nignore-whitespace = false\n'
)
first = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Reviewer\n"
second = "AI-Generation: G1\nAssisted-by: Example Model\nHuman-Review: H0\nReviewed-by: Reviewer\n"
description = area / "description"
description.write_text(second)
rng = random.Random(20261211)
histories = {}
for i in range(180):
    old = [rng.choice(("a", "b", "c", "", "    a", "    b")) for _ in range(rng.randrange(4, 25))]
    new = old.copy()
    for _ in range(rng.randrange(1, 8)):
        index = rng.randrange(0, len(new) + 1)
        if index < len(new) and rng.randrange(2):
            new.pop(index)
        else:
            new.insert(index, rng.choice(("a", "b", "c", "", "    a", "    b")))
    if not new:
        new = ["a"]
    path = f"{i:03}.txt"
    histories[path] = (old, new)
    (repo / path).write_text("\n".join(old) + "\n")

git("add", "-A")
git("commit", "-qm", "Base", "-m", first)
git("switch", "-qc", "feature")
for path, (_, new) in histories.items():
    (repo / path).write_text("\n".join(new) + "\n")
git("add", "-A")
git("commit", "-qm", "Feature")
before = report("--declare-from", str(description), "--base", "main")
git("switch", "-q", "main")
git("merge", "-q", "--no-ff", "-m", "Landing", "-m", second, "feature")
after = report("--landed")
mismatches = [path for path in histories if before[path] != after[path]]
print(f"{len(mismatches)} / {len(histories)} text files differ in preview and landed generation")
for path in mismatches[:3]:
    print(path, histories[path], before[path], after[path])
