"""Exit codes, options and outputs of section 6 and 8, on scratch repositories."""
import tempfile
from mk import *
def sh(tag, res, n=1, w=230):
    c, o, e = res
    t = [l for l in (e + o).splitlines() if l.strip()][:n]
    print(f"[exit {c}] {tag}" + "".join(f"\n       {l[:w]}" for l in t))
def hist(name):
    r = Repo(name); r.write("SIGNOFF.toml", SIGNOFF_H); r.write("src/f.py", "a\nb\n"); r.commit("init" + decl()); return r
D = HERE / "desc.md"; D.write_text("AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H2\nReviewed-by: Jane\n")
r = hist("p1")
print("--- usage errors (6.1, 6.2)")
for a in (["lint", "--decl", str(D)], ["lint", "--stric"], ["report", "--js"], ["lint", "--max-files", "-1"], ["lint", "--author", "x"], ["lint", "--base", "main"], ["lint", "--landed", "--declare-from", str(D)],
          ["lint", "--allow-protected-change"], ["report", "--since", "HEAD"], ["report", "--weight", "lines"], ["report", "--depth", "1"], ["report", "--markdown"], ["report", "--json", "--files"], ["report", "--tree", "--json", "--depth", "0", "--weight", "lines", "--files"],
          ["report", "--title", "x"], ["report", "--html", str(HERE / "o.html"), "--json"], ["diff", "nonexistent"], ["diff", "HEAD", "--files", "--depth", "3"], ["diff", "HEAD", "-a", "A1"], ["diff", "HEAD", "-g", "G1"], ["diff", "HEAD", "--author", "x"],
          ["badge", "--markdown", "--out", str(HERE / "b0")], ["badge", "--commits", "--weight", "lines"], ["badge", "--commits", "--landed"], ["guide"], ["guide", "--role", "dev", "--agents-md"], ["gc", "--dry-run"], ["attest", "-a", "A0", "src/f.py"], ["attest", "src/f.py"],
          ["correct", "HEAD"], ["annotate", "src", "-g", "G0"], ["annotate", "src", "-g", "G0", "-H", "H1", "--reviewed-by", "J", "-a", "A1"], ["template"], ["pr-body", "--offline", "--effort", "high"], ["lint", "--root", "."], ["nosuch"], []):
    c, o, e = r.ais(*a); kind = "json" if o.lstrip().startswith("{") else ""
    sh(" ".join(x if len(x) < 30 else "…" + x[-12:] for x in a) + (" -> JSON" if kind else ""), (c, "" if kind else o, e))
print("--- report, diff, badge return 0 whatever the declarations (6.2)")
r.write("src/g.py", "x\n"); bad = r.commit("bad\n\nAI-Generation: g3\nHuman-Review: H2\n")
for a in (["lint"], ["report"], ["report", "--json"], ["report", "--tree", "--json"], ["diff", "HEAD~1", "--json"], ["badge", "--out", str(HERE / "b1")], ["badge", "--commits", "--out", str(HERE / "b2")]):
    c, o, e = r.ais(*a); print(f"[exit {c}] {' '.join(a[:3])}")
c, d, e = r.js("report", "--json"); g = [f for f in d["files"] if f["path"] == "src/g.py"][0]
print("   src/g.py:", {k: g[k] for k in ("AI-Generation", "Human-Review", "AI-Review", "Findings")}, "errors:", len(g["errors"]))
c, t, e = r.js("report", "--tree", "--json"); print("   tree counts AI-Generation:", t["counts"]["AI-Generation"], "| root name:", t["name"], "path:", repr(t["path"]))
c, x, e = r.js("diff", "HEAD~1", "--json"); print("   diff total levels_added:", x["total"]["levels_added"], "| before/after AI-Generation:", x["before"]["AI-Generation"], x["after"]["AI-Generation"])
for d_ in ("b1", "b2"):
    for f in sorted((HERE / d_).glob("*.json")): print("   ", d_, f.name, f.read_text().strip()[:150])
print("--- the same checkout under another folder name: report --tree --json (2.1 lists no such input)")
other = HERE / "repos" / "another-name"; shutil.rmtree(other, ignore_errors=True); shutil.copytree(r.root, other, symlinks=True)
a = subprocess.run([AIS, "--root", str(r.root), "report", "--tree", "--json"], capture_output=True, text=True).stdout
b = subprocess.run([AIS, "--root", str(other), "report", "--tree", "--json"], capture_output=True, text=True).stdout
print("   identical:", a == b, "| differing lines:", [(x.strip(), y.strip()) for x, y in zip(a.splitlines(), b.splitlines()) if x != y][:3])
print("--- exit code 2 conditions (6.2)")
s = Repo("shallow_src"); s.write("SIGNOFF.toml", SIGNOFF_H); s.write("f", "a\n"); s.commit("a" + decl()); s.write("f", "a\nb\n"); s.commit("b" + decl())
sc = HERE / "repos" / "shallow"; shutil.rmtree(sc, ignore_errors=True)
subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{s.root}", str(sc)], check=True, env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull})
for a in (["lint"], ["report", "--json"], ["badge", "--out", str(HERE / "b3")], ["badge", "--commits", "--out", str(HERE / "b3")], ["diff", "HEAD", "--json"], ["gc", "--dry-run"], ["guide", "--role", "dev"]):
    p = subprocess.run([AIS, "--root", str(sc), *a], capture_output=True, text=True); print(f"[exit {p.returncode}] shallow clone: {' '.join(a[:2])}: {(p.stderr or p.stdout).strip()[:110]}")
n = Repo("nogit", git=False); n.write("SIGNOFF.toml", SIGNOFF_H); n.write("f.py", "a\n")
envng = {"GIT_CEILING_DIRECTORIES": str(n.root.parent)}
c, d, e = n.js("report", "--json"); print(f"[exit {c}] history mode outside a work tree: mode={d and d['mode']}; stderr: {e.strip()[:160]}")
sh("   lint", n.ais("lint"), 2); sh("   lint --strict", n.ais("lint", "--strict"), 2)
e0 = Repo("empty"); e0.write("SIGNOFF.toml", SIGNOFF_H); sh("no files: lint", e0.ais("lint")); c, d, e = e0.js("report", "--json"); print("   report --json problems:", d and d["problems"])
v = hist("v3"); v.write("SIGNOFF.toml", SIGNOFF_H.replace("version = 4", "version = 3")); sh("version = 3", v.ais("lint")); v.write("SIGNOFF.toml", SIGNOFF_H.replace("version = 4", "version = 5")); sh("version = 5", v.ais("lint"))
v.write("SIGNOFF.toml", SIGNOFF_H + "colour = 1\n"); sh("unknown key", v.ais("report", "--json"))
v.write("SIGNOFF.toml", SIGNOFF_H + 'default-branch = "nosuch"\n'); sh("default-branch names nothing", v.ais("lint"))
print("--- GITHUB_REF of a merge queue, and --landed (8)")
q = hist("queue"); q.git("switch", "-q", "-c", "gh-readonly-queue/main/pr-7-abc"); q.write("src/f.py", "a\nb\nc\n"); q.commit("Change (#7)" + decl("G2", "H2"))
Q = {"GITHUB_REF": "refs/heads/gh-readonly-queue/main/pr-7-abc"}
for a in (["lint"], ["report", "--json"], ["diff", "main", "--json"], ["badge", "--out", str(HERE / "b4")]):
    for env, tag in (({}, "plain   "), (Q, "queue   "), (None, "--landed")):
        if env is None:
            if a[0] == "diff": print("   diff has no --landed option"); continue
            c, o, e = q.ais(*a, "--landed")
        else: c, o, e = q.ais(*a, env=env)
        what = ""
        if a[-1] == "--json":
            j = json.loads(o)
            what = [(p["runs"], p["AI-Generation"], p["advisory"], p["kinds"]["AI-Generation"]) for f in j["files"] for p in f["parts"]] if "rows" not in j else ("levels_added", j["total"]["levels_added"]["AI-Generation"], "note", j["note"])
        elif a[0] == "badge": what = json.loads((HERE / "b4/aisignoff-generation.json").read_text())["message"]
        print(f"[exit {c}] {tag} {' '.join(a[:2])}: {what}")
print("--- a pull request into another branch than the default one (--base)")
b = hist("otherbase"); b.git("switch", "-q", "-c", "release"); b.write("rel.txt", "r\n"); b.commit("release only" + decl())
b.git("switch", "-q", "-c", "pr"); b.write("src/f.py", "a\nb\nc\n"); b.commit("wip")
for base in ("main", "release"):
    c, d, e = b.js("report", "--json", "--declare-from", str(D), "--base", base)
    print(f"   --base {base}: applies={d['pull_request']['applies']}; f.py parts:", [(p["runs"], p["AI-Generation"], p["advisory"]) for f in d["files"] if f["path"] == "src/f.py" for p in f["parts"]])
    sh(f"   lint --base {base}", b.ais("lint", "--declare-from", str(D), "--base", base), 2)
print("--- guide (6.5), pre-commit (6.6)")
gdir = hist("guide"); c, o, e = gdir.ais("guide", "--agents-md"); print("   AGENTS.md markers:", [l for l in (gdir.root / "AGENTS.md").read_text().splitlines() if "aisignoff:" in l])
c, o, e = gdir.ais("guide", "--skills"); print("   skills:", sorted(str(p.relative_to(gdir.root)) for p in (gdir.root / ".claude/skills").rglob("*.md")))
print("--- cache trust (7): a damaged or foreign cache file")
k = hist("cache");
for i in range(4): k.write("src/f.py", "a\nb\n" + "c\n" * (i + 1)); k.commit(f"c{i}" + decl(["G1", "G2"][i % 2]))
c, base, e = k.ais("report", "--json", env={"AISIGNOFF_NO_CACHE": "1"}); k.ais("report", "--json")
files = sorted((k.root / ".git/aisignoff").glob("*")); print("   cache files:", [f.name[:20] for f in files])
import gzip
good = files[-1].read_bytes()
for tag, data in (("garbage", b"garbage"), ("truncated", good[:len(good) // 2]), ("empty", b""), ("valid gzip, wrong JSON", gzip.compress(b'{"x": 1}')), ("valid gzip, a list", gzip.compress(b'[1, 2]'))):
    files[-1].write_bytes(data); c, o, e = k.ais("report", "--json"); print(f"   [exit {c}] {tag}: {'same result' if o == base else 'DIFFERENT: ' + e.strip()[:200]}")
try:
    j = json.loads(gzip.decompress(good)); print("   cache top-level keys:", sorted(j)[:12] if isinstance(j, dict) else type(j))
except Exception as ex: print("   cache not gzip-json:", ex)
