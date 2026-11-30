#!/usr/bin/env python3
"""Contract 2.4/7 probe: the blame cache changes only how long a run takes.

usage: probe_cache.py /path/to/aisignoff [seed]

Grows a random history on main (direct commits, pull request merges with declared merge commits, renames,
reverts of lines, an ignore-revs file added midway, -w toggled in SIGNOFF.toml) and after every step runs
`report --json` with the cache on (reusing .git/aisignoff/ from the earlier steps) and with AISIGNOFF_NO_CACHE=1,
and prints PASS when they agree. Then damages the cache files in several ways and checks the cached run still
agrees and exits 0. Repository: /tmp/aisignoff-review/git-exit/cache/repo.
"""
import gzip
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

AIS = sys.argv[1]
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 7
rng = random.Random(SEED)
BASE = Path("/tmp/aisignoff-review/git-exit/cache")
shutil.rmtree(BASE, ignore_errors=True)
REPO = BASE / "repo"
REPO.mkdir(parents=True)
(BASE / "gitconfig").write_text("")
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITHUB_", "AISIGNOFF_"))}
ENV.update(GIT_CONFIG_GLOBAL=str(BASE / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", LC_ALL="C.UTF-8",
           GIT_AUTHOR_NAME="Dev", GIT_AUTHOR_EMAIL="d@x", GIT_COMMITTER_NAME="Dev", GIT_COMMITTER_EMAIL="d@x")
TOML = '''version = 4

[history]
enabled = true
default-branch = "main"
{extra}
[[annotations]]
path = "**"
AI-Generation = "G3"
Human-Review = "H1"
AI-Review = "A0"
Assisted-by = ["Claude Opus 5.5 (Anthropic)"]
Reviewed-by = ["Dev"]
'''
LEVELS = ["H0", "H1", "H2", "H3"]
FAILS = 0


def decl(h):
    return (f"AI-Generation: G2\nHuman-Review: {h}\nAI-Review: A0\nAssisted-by: Claude Opus 5.5 (Anthropic)\n"
            "Reviewed-by: Dev\n")


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], check=True, capture_output=True, env=ENV).stdout.decode()


def commit(msg):
    git("add", "-A")
    git("commit", "-q", "--allow-empty", "-m", msg)


def report(cache):
    env = {**ENV, "AISIGNOFF_NO_CACHE": "" if cache else "1"}
    r = subprocess.run([AIS, "report", "--json"], cwd=REPO, env=env, capture_output=True)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def compare(step):
    global FAILS
    c = report(True)
    n = report(False)
    if c == n and c[0] == 0:
        print(f"PASS  step {step}: cached run = uncached run")
        return
    FAILS += 1
    print(f"FAIL  step {step}: cached exit {c[0]}, uncached exit {n[0]}; stderr {c[2][-200:]!r} {n[2][-200:]!r}")
    import difflib
    for line in list(difflib.unified_diff(n[1].splitlines(), c[1].splitlines(), "uncached", "cached", lineterm="",
                                          n=0))[:20]:
        print("        " + line)


files = {f"f{i}.txt": [f"f{i} line {k}" for k in range(12)] for i in range(4)}
extra = ""


def write_all():
    for name, lines in files.items():
        (REPO / name).write_text("".join(x + "\n" for x in lines))
    (REPO / "SIGNOFF.toml").write_text(TOML.format(extra=extra))


def mutate(tag):
    name = rng.choice(sorted(files))
    lines = files[name]
    op = rng.random()
    if op < 0.4 and lines:
        k = rng.randrange(len(lines))
        lines[k] = lines[k] + f" ({tag})"
    elif op < 0.6:
        lines.insert(rng.randrange(len(lines) + 1), f"new {tag}")
    elif op < 0.75 and len(lines) > 3:
        del lines[rng.randrange(len(lines))]
    elif op < 0.85:
        k = rng.randrange(len(lines)) if lines else 0
        lines[k:k] = ["    " + x for x in lines[k:k + 2]]  # whitespace-only duplicates
    else:
        new = f"r{tag}.txt"
        files[new] = files.pop(name)
        (REPO / name).unlink()


git("init", "-q", "-b", "main")
write_all()
commit("init\n\n" + decl("H1"))
compare(0)
for step in range(1, 25):
    kind = rng.random()
    if kind < 0.45:
        mutate(f"s{step}")
        write_all()
        commit(f"direct {step}\n\n" + decl(rng.choice(LEVELS)))
    else:
        git("switch", "-q", "-c", f"pr{step}")
        for j in range(rng.randint(1, 3)):
            mutate(f"s{step}c{j}")
            write_all()
            commit(f"pr {step} commit {j}")
        git("switch", "-q", "main")
        git("merge", "-q", "--no-ff", f"pr{step}", "-m", f"Merge pull request #{step} from x/y\n\n" +
            decl(rng.choice(LEVELS)))
        # keep the model in step with main's working tree after the merge
        files = {p.name: p.read_text().splitlines() for p in REPO.glob("*.txt")}
    if step == 12:  # an ignore-revs file that lists an earlier commit
        (REPO / ".git-blame-ignore-revs").write_text(git("rev-parse", "HEAD~2").strip() + "\n")
        commit("ignore revs\n\n" + decl("H1"))
    if step == 18:
        extra = "ignore-whitespace = true\n"
        write_all()
        commit("whitespace\n\n" + decl("H1"))
    if step == 21:
        extra = ""
        write_all()
        commit("whitespace off\n\n" + decl("H1"))
    compare(step)

# damaged caches: the cached run must still give the same result, exit 0 and no traceback
folder = REPO / ".git" / "aisignoff"
report(True)
cached = sorted(folder.glob("blame-*.json.gz"))
print(f"INFO  cache files: {[p.name for p in cached]}")


def damage(name, fn):
    global FAILS
    backup = {p: p.read_bytes() for p in folder.glob("*")}
    for p in sorted(folder.glob("blame-*.json.gz")):
        fn(p)
    # a new commit, so the run starts from the damaged cache rather than its own base
    files["f-extra.txt"] = ["x"]
    write_all()
    commit(f"extra {name}\n\n" + decl("H2"))
    c = report(True)
    n = report(False)
    ok = c == n and c[0] == 0 and "Traceback" not in c[2]
    FAILS += not ok
    print(f"{'PASS' if ok else 'FAIL'}  damaged cache ({name}): cached exit {c[0]}"
          f"{'' if c[1] == n[1] else ', output differs from uncached'} {c[2].strip()[-160:]}")
    for p, data in backup.items():
        if p.exists():
            p.chmod(0o644)
        p.write_bytes(data)


damage("truncated gzip", lambda p: p.write_bytes(p.read_bytes()[:20]))
damage("not gzip", lambda p: p.write_bytes(b"hello"))
damage("gzip of invalid JSON", lambda p: p.write_bytes(gzip.compress(b"{not json")))
damage("JSON list instead of object", lambda p: p.write_bytes(gzip.compress(b"[1,2,3]")))


def wrong_types(p):
    data = json.loads(gzip.decompress(p.read_bytes()))
    for k in list(data):
        if k not in ("key", "commit"):
            data[k] = 5
    p.chmod(0o644)
    p.write_bytes(gzip.compress(json.dumps(data).encode()))


damage("right key and commit, other fields of wrong type", wrong_types)


def bad_rows(p):
    data = json.loads(gzip.decompress(p.read_bytes()))
    for k, v in data.items():
        if isinstance(v, dict):
            for kk in v:
                if isinstance(v[kk], list):
                    v[kk] = [[1, 999, 1, 999, 0]]
    p.write_bytes(gzip.compress(json.dumps(data).encode()))


damage("rows pointing at indexes that don't exist", bad_rows)


def unreadable(p):
    p.chmod(0)


damage("cache file unreadable", unreadable)
for p in folder.glob("*"):
    p.chmod(0o644)
print(f"\n{FAILS} FAIL (seed {SEED})")
