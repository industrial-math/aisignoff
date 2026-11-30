"""Cache vs no cache (AISIGNOFF_NO_CACHE=1): report --json must be identical (contract §2.4, §7, docs/cache.md).
Each step warms the cache, changes something, then compares a cached run with an uncached one.
Usage: python probe_cache.py /path/to/aisignoff"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import Repo, show, DECL  # noqa: E402

TOOL = str(Path(sys.argv[1]).resolve())
ON, OFF = {"AISIGNOFF_NO_CACHE": "0"}, {"AISIGNOFF_NO_CACHE": "1"}


def digest(r, *args):
    out = r.aisignoff("report", "--json", *args, env=ON)
    on = json.loads(out.stdout)
    off = json.loads(r.aisignoff("report", "--json", *args, env=OFF).stdout)
    return on, off


def check(r, step, *args):
    on, off = digest(r, *args)
    same = on == off
    detail = ""
    if not same:
        for a, b in zip(on["files"], off["files"]):
            if a != b:
                detail = f" first difference in {a['path']}"
                break
    cache = sorted(p.name[:20] for p in (r.root / ".git" / "aisignoff").glob("blame-*")) if (r.root / ".git" / "aisignoff").is_dir() else []
    show(f"{step}: cached == uncached{detail} (cache files {len(cache)})", True, same)


def build(r):
    r.write("a.py", "".join(f"x{i} = {i}\n" for i in range(30)))
    r.write("bin.dat", b"\0" + b"v1")
    r.write("img.png", b"\0PNG1")
    r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    t = (r.root / "a.py").read_text().replace("x5 = 5", "x5 = 55")
    r.write("a.py", t); r.write("bin.dat", b"\0v2"); r.commit("agent", "G3")
    r.git("switch", "-q", "main")
    r.merge("feat", "G2H1A1")
    r.write("b.py", "y = 1\n"); r.commit("direct", "G0H2")


r = Repo(TOOL)
try:
    build(r)
    check(r, "fresh repo (cold cache)")
    check(r, "same commit (warm)")
    # new commits on main: merge with a branch commit that raises generation, and a binary edit
    r.git("switch", "-qc", "feat2")
    t = (r.root / "a.py").read_text().replace("x20 = 20", "x20 = 200")
    r.write("a.py", t); r.write("img.png", b"\0PNG2"); r.commit("agent2", "G3")
    r.git("switch", "-q", "main")
    r.merge("feat2", "G1H1A2")
    check(r, "after a new merge on main (cache from older commit)")
    # binary unit renamed exactly after the cached commit, then edited inside a merge
    r.git("mv", "img.png", "pic.png"); r.commit("rename", "G0H1")
    check(r, "after exact rename of a binary unit")
    # whitespace-only change, then toggle ignore-whitespace
    t = (r.root / "a.py").read_text().replace("x1 = 1", "x1  =  1")
    r.write("a.py", t); r.commit("ws", "G3H1A0")
    check(r, "after a whitespace-only commit")
    sig = (r.root / "SIGNOFF.toml").read_text()
    r.write("SIGNOFF.toml", sig.replace("enabled = true", "enabled = true\nignore-whitespace = false"))
    r.commit("ws off", "G0H1")
    check(r, "after ignore-whitespace = false")
    r.write("SIGNOFF.toml", sig); r.commit("ws on", "G0H1")
    check(r, "after ignore-whitespace back on")
    # a reformat commit, then list it in .git-blame-ignore-revs
    t = (r.root / "a.py").read_text().replace("x2 = 2", "x2=2")
    r.write("a.py", t); fmt = r.commit("format", "none")
    check(r, "after a reformat commit")
    r.write(".git-blame-ignore-revs", fmt + "\n"); r.commit("ignore", "G0H1")
    check(r, "after adding to ignore-revs")
    # record files and SIGNOFF.toml attestations
    blob = r.git("rev-parse", "HEAD:a.py")
    r.write("reviews/r.toml", f'[[attestations]]\npath = "a.py"\nblob = "{blob}"\nAI-Review = "A1"\n'
            f'AI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "minor"\n')
    r.commit("review", "none")
    check(r, "after adding a record file")
    # history rewrite of a non-default branch: check out a rewritten feature branch
    r.git("switch", "-qc", "topic")
    r.write("c.py", "z = 1\n"); r.commit("topic 1", "G3")
    check(r, "on a feature branch")
    r.git("commit", "-q", "--amend", "-m", "topic 1 rewritten", "-m", DECL["G1"])
    check(r, "on the rewritten feature branch")
    r.git("switch", "-q", "main")
    # rewrite main's last commit (not supported by §9, but the cache must not be used then)
    r.git("commit", "-q", "--amend", "-m", "review amended")
    check(r, "after amending main's last commit")
    # cache files from a different git version must not be used: tamper the key is not possible from outside,
    # so check that the key covers git --version by inspecting the cache key per git version
    folder = r.root / ".git" / "aisignoff"
    import gzip
    keys = set()
    for f in folder.glob("blame-*.json.gz"):
        keys.add(json.loads(gzip.open(f, "rt").read())["key"])
    print(f"info cache keys in use: {sorted(keys)}")
finally:
    r.close()


# Scenario 2: a long-lived branch forked before the cached commit and merged after it (writer blame through the cache)
r = Repo(TOOL)
try:
    r.write("m.py", "".join(f"m{i}\n" for i in range(40))); r.write("u.bin", b"\0u1"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "long")
    t = (r.root / "m.py").read_text().replace("m30\n", "LONG30\n"); r.write("m.py", t); r.commit("long agent", "G3")
    r.git("switch", "-q", "main")
    t = (r.root / "m.py").read_text().replace("m3\n", "MAIN3\n"); r.write("m.py", t); r.commit("main 1", "G1H1A2")
    r.git("switch", "-qc", "short")
    t = (r.root / "m.py").read_text().replace("m10\n", "SHORT10\n"); r.write("m.py", t); r.commit("short agent", "G3")
    r.git("switch", "-q", "main"); r.merge("short", "G2H1A1")
    check(r, "scenario 2: before the long branch lands (warm cache)")
    r.git("switch", "-q", "long"); r.write("u.bin", b"\0u2"); r.commit("long unit", "G3"); r.git("switch", "-q", "main")
    r.merge("long", "G1H1A2")
    check(r, "scenario 2: long-lived branch merged after the cached commit")
    # merge main into a branch, then land it (writer of main's lines is behind the cache)
    r.git("switch", "-qc", "upd")
    t = (r.root / "m.py").read_text().replace("m20\n", "UPD20\n"); r.write("m.py", t); r.commit("upd agent", "G3")
    r.git("switch", "-q", "main"); r.write("other.txt", "o\n"); r.commit("main 2", "G0H1")
    check(r, "scenario 2: warm before update-branch merge")
    r.git("switch", "-q", "upd"); r.git("merge", "-q", "--no-ff", "main", "-m", "Merge main into upd")
    r.git("switch", "-q", "main"); r.merge("upd", "G0H2")
    check(r, "scenario 2: after landing a branch that merged main")
    # git version change: a wrapper reporting another version must produce another cache key
    import gzip, os, stat
    wrap = Path(r.dir.name) / "bin"; wrap.mkdir()
    real = __import__("shutil").which("git")
    (wrap / "git").write_text(f'#!/bin/sh\nif [ "$1" = "--version" ]; then echo "git version 2.99.1"; exit 0; fi\nexec {real} "$@"\n')
    (wrap / "git").chmod(0o755)
    key = lambda: {json.loads(gzip.open(f, "rt").read())["key"] for f in (r.root / ".git/aisignoff").glob("blame-*")}
    head = r.git("rev-parse", "HEAD")
    before = json.loads(gzip.open(r.root / f".git/aisignoff/blame-{head}.json.gz", "rt").read())["key"]
    r.aisignoff("report", "--json", env={**ON, "PATH": f"{wrap}:{os.environ['PATH']}"})
    after = json.loads(gzip.open(r.root / f".git/aisignoff/blame-{head}.json.gz", "rt").read())["key"]
    show("cache key changes with git --version", True, before != after)
finally:
    r.close()
