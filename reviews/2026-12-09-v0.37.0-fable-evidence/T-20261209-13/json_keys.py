"""Harvest the keys and types that report --json, report --tree --json and diff --json emit over scratch repositories,
to compare with docs/report.md "JSON output"."""
import json, sys
from collections import defaultdict
from mk import *
seen = defaultdict(lambda: defaultdict(set))   # object kind -> key -> {type@scenario...}
count = defaultdict(lambda: defaultdict(int)); total = defaultdict(int)
def ty(v):
    if v is None: return "null"
    if isinstance(v, bool): return "bool"
    if isinstance(v, list): return "list[" + ",".join(sorted({ty(x) for x in v})) + "]"
    return type(v).__name__
def note(kind, obj, scen):
    total[(kind, scen)] += 1
    for k, v in obj.items():
        seen[kind][k].add(ty(v)); count[(kind, scen)][k] += 1
def walk_tree(n, scen, top=True):
    kind = "tree.root" if top else f"tree.{n.get('type')}"
    note(kind, n, scen)
    for p in n.get("parts", []) or []:
        note("tree.file.part", p, scen)
    for c in n.get("children", []) or []:
        walk_tree(c, scen, False)
def harvest(r, scen, extra=(), base="main"):
    c, d, e = r.js("report", "--json", *extra)
    assert d is not None, (scen, e)
    note("report.top", d, scen)
    for f in d["files"]:
        note("report.file", f, scen)
        for p in f.get("parts", []) or []:
            note("report.part", p, scen)
            note("report.part.kinds", p["kinds"], scen)
    if "pull_request" in d: note("report.pull_request", d["pull_request"], scen)
    c, t, e = r.js("report", "--tree", "--json", *extra)
    assert t is not None, (scen, e)
    walk_tree(t, scen)
    if "pull_request" in t: note("tree.pull_request", t["pull_request"], scen)
    dextra = [x for x in extra if x not in ("--base", "main")] if "--declare-from" in extra else []
    c, x, e = r.js("diff", base, "--json", *dextra)
    if x is None:
        print(f"[{scen}] diff --json: exit {c}: {e.strip()[:200]}")
    else:
        note("diff.top", x, scen)
        for row in x["rows"]: note("diff.row", row, scen)
        note("diff.total", x["total"], scen)
        for a in x["attested"]: note("diff.attested", a, scen)
    return d, t, x

# 1 static, valid + invalid
r = Repo("static")
r.write("SIGNOFF.toml", 'version = 4\n[[annotations]]\npath = "a/**"\nAI-Generation = "G0"\nHuman-Review = "H0"\nReviewed-by = "Jane"\nAI-Review = "A1"\nAI-Reviewed-by = "X, new session"\nAI-Review-Findings = "minor"\n[[annotations]]\npath = "b/**"\nAI-Generation = "G1"\nHuman-Review = "H2"\n')
r.write("a/f.py", "a\n"); r.write("b/g.py", "b\n"); r.write("c/h.py", "c\n")
r.commit("init"); r.write("a/f.py", "a\nb\n"); r.commit("two")
harvest(r, "static", base="HEAD~1")
# 2 no SIGNOFF.toml
r = Repo("nosignoff"); r.write("f.py", "a\n"); r.commit("init"); r.write("f.py", "a\nb\n"); r.commit("two")
for cmd in (["report", "--json"], ["report", "--tree", "--json"], ["diff", "HEAD~1", "--json"]):
    c, o, e = r.ais(*cmd); print("[nosignoff]", cmd, "exit", c, (o + e).strip()[:160])
# 3 history
r = Repo("hist")
r.write("SIGNOFF.toml", SIGNOFF_H); r.write("src/f.py", "a\nb\n"); r.write("src/e.py", ""); r.write("bin/x.bin", b"\x00\xff")
c1 = r.commit("init" + decl())
r.write("src/g.py", "x\n"); c2 = r.commit("undeclared one")
r.write("src/h.py", "x\n"); c3 = r.commit("partial\n\nAI-Generation: g9\nAssisted-by: M\nHuman-Review: H2\n")
r.write("reviews/r.md", "report\n")
r.write("reviews/a.toml", f'[[attestations]]\ncommit = "{c1}"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol 6.2 (OpenAI), reviews/r.md"\nAI-Review-Findings = "major"\n')
r.commit("review" + decl("G0"))
harvest(r, "history-landed", base=c1)
# a problem of the repository: [[commits]] entry that points nowhere
r.write("SIGNOFF.toml", SIGNOFF_H + f'[[commits]]\ncommit = "{"0"*40}"\nAI-Generation = "G1"\nAssisted-by = "M"\n')
r.commit("bad entry" + decl("G0"))
d, t, x = harvest(r, "history-problems", base=c1)
print("[history-problems] report.problems:", d["problems"][:1], "diff.problems:", (x or {}).get("problems"))
r.write("SIGNOFF.toml", SIGNOFF_H); r.commit("fix entry" + decl("G0"))
# a pull request with a self record
r.git("switch", "-q", "-c", "pr")
r.write("src/f.py", "a\nb\nc\n"); r.write("reviews/pr.md", "report\n")
r.write("reviews/pr.toml", '[[attestations]]\ncommit = "self"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol 6.2 (OpenAI), reviews/pr.md"\nAI-Review-Findings = "minor"\n')
r.commit("wip")
(HERE / "desc.md").write_text("AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H2\nReviewed-by: Jane\n")
(HERE / "desc_bad.md").write_text("AI-Generation: G2\nHuman-Review: H2\nAI-Review: A2\n")
harvest(r, "history-branch-nodecl")
d, t, x = harvest(r, "history-declare-from", ("--declare-from", str(HERE / "desc.md"), "--base", "main"))
print("[declare-from] pull_request:", json.dumps(d["pull_request"]))
d, t, x = harvest(r, "history-declare-from-bad", ("--declare-from", str(HERE / "desc_bad.md"), "--base", "main"))
print("[declare-from-bad] pull_request:", json.dumps(d["pull_request"])[:600])
# into another base
r.git("branch", "release", "main")
c, d, e = r.js("report", "--json", "--declare-from", str(HERE / "desc.md"), "--base", "release")
print("[other base] exit", c, json.dumps(d["pull_request"]) if d else e[:300])
if d: note("report.pull_request", d["pull_request"], "other-base")

print()
for kind in sorted(seen):
    scens = sorted({s for (k, s) in total if k == kind})
    print(f"== {kind}")
    for key in seen[kind]:
        always = [s for s in scens if count[(kind, s)][key] == total[(kind, s)]]
        some = [s for s in scens if 0 < count[(kind, s)][key] < total[(kind, s)]]
        never = [s for s in scens if count[(kind, s)][key] == 0]
        cond = "always" if not some and not never else f"always in {always}; sometimes in {some}; never in {never}"
        print(f"   {key:22s} {sorted(seen[kind][key])}  {cond}")
