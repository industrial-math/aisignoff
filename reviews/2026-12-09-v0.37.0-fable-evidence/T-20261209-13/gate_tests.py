"""The gate against docs/gate.md and contract section 10: what it judges, and that it can't fail what has landed."""
from mk import *
GATE = '''version = 1
inherit = false
[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "6"
tier = { medium = 2, high = 3 }
[[model]]
name = "GPT Sol"
vendor = "OpenAI"
version = "6"
tier = { low = 1, high = 3 }
[[model]]
name = "Tiny"
tier = 0
[[develop]]
path = "**"
min-tier = 0
[[develop]]
path = "src/**"
min-tier = 2
[[review]]
path = "**"
min-tier = { A1 = 0, A2 = 2, A3 = 2 }
tier-diff = 0
[[review]]
path = "src/**"
min-tier = 2
tier-diff = 0
min-human = "H1"
min-ai = "A1"
'''
def show(tag, res, n=3):
    c, o, e = res
    lines = [l for l in (o + e).splitlines() if l.startswith(("✗", "!", "aisignoff"))][:n]
    print(f"[{tag}] exit {c}")
    for l in lines: print("     ", l[:330])
def desc(text):
    p = HERE / "d.md"; p.write_text(text); return str(p)
def base_repo(name, gate=GATE):
    r = Repo(name)
    r.write("SIGNOFF.toml", SIGNOFF_H); r.write(".github/aisignoff-gate.toml", gate)
    r.write("src/f.py", "a\nb\n"); r.write("doc.md", "x\n")
    # history: a model the ranking doesn't have, H0, no AI review
    r.commit("init\n\nAI-Generation: G3\nAssisted-by: old-model-1\nHuman-Review: H0\nReviewed-by: Jane\n")
    return r
D = lambda m="Claude Opus 6 (Anthropic) [effort=high]", h="H1": f"AI-Generation: G2\nAssisted-by: {m}\nHuman-Review: {h}\nReviewed-by: Jane\n"
def rec(level, who, findings="none", extra=""):
    return f'[[attestations]]\ncommit = "self"\n{extra}AI-Review = "{level}"\nAI-Reviewed-by = "{who}, reviews/pr.md"\nAI-Review-Findings = "{findings}"\n'
def pr(r, record=None, path="src/f.py"):
    r.git("switch", "-q", "-c", "pr")
    r.write(path, "a\nb\nc\n")
    if record:
        r.write("reviews/pr.md", "report\n"); r.write("reviews/pr.toml", record)
    r.commit("wip")

print("--- T1 landed history under a strict gate")
r = base_repo("g1")
show("plain lint on main", r.ais("lint"))
show("lint --landed", r.ais("lint", "--landed"))
print("--- T3 a pull request")
pr(r)
show("src change, no AI review (min-ai A1 for src/**)", r.ais("lint", "--declare-from", desc(D())))
r = base_repo("g3b"); pr(r, rec("A1", "GPT Sol 6 (OpenAI) [effort=low]"))
show("A1 by tier-1 reviewer on src (min-tier 2)", r.ais("lint", "--declare-from", desc(D())))
r = base_repo("g3c"); pr(r, rec("A2", "GPT Sol 6 (OpenAI) [effort=high]"))
show("A2 by tier-3 other model: passes?", r.ais("lint", "--declare-from", desc(D())))
show("  same, writer effort medium (tier 2 ok)", r.ais("lint", "--declare-from", desc(D("Claude Opus 6 (Anthropic) [effort=medium]"))))
show("  same, writer without effort (smallest tier 2)", r.ais("lint", "--declare-from", desc(D("Claude Opus 6 (Anthropic)"))))
show("  same, writer effort max (not allowed)", r.ais("lint", "--declare-from", desc(D("Claude Opus 6 (Anthropic) [effort=max]"))))
show("  same, writer unknown model", r.ais("lint", "--declare-from", desc(D("claude-opus-6"))))
show("  same, writer Tiny (tier 0 < develop 2 on src)", r.ais("lint", "--declare-from", desc(D("Tiny"))))
show("  same, H0 (min-human H1 on src)", r.ais("lint", "--declare-from", desc(D(h="H0").replace("\nReviewed-by: Jane", "\nReviewed-by: Jane"))))
r = base_repo("g3d"); pr(r, rec("A2", "Claude Opus 6.1 (Anthropic) [effort=high]"))
show("A2 by another version of the writer", r.ais("lint", "--declare-from", desc(D())))
r = base_repo("g3e"); pr(r, rec("A1", "Claude Opus 6 (Anthropic) [effort=high], the same session, a self-check"))
show("A1 self-check with a ranking", r.ais("lint", "--declare-from", desc(D())))
r = base_repo("g3f"); pr(r, None, path="doc.md")
show("doc.md change without review (only ** rules)", r.ais("lint", "--declare-from", desc(D("Tiny", "H0"))))
print("--- T4 one new line in a file whose landed lines break today's rules: only the new line is judged")
r = base_repo("g4"); pr(r, rec("A1", "GPT Sol 6 (OpenAI) [effort=high]"))
c, d, e = r.js("report", "--json", "--declare-from", desc(D()))
for p in [p for f in d["files"] if f["path"] == "src/f.py" for p in f["parts"]]:
    print("     ", p["runs"], p["AI-Generation"], p["Human-Review"], p["AI-Review"], p["Assisted-by"], "errors:", p["errors"])
show("lint", r.ais("lint", "--declare-from", desc(D())))
print("--- T6 a pull request that loosens the gate for itself")
r = base_repo("g6"); r.git("switch", "-q", "-c", "pr"); r.write("src/f.py", "a\nb\nc\n")
r.write(".github/aisignoff-gate.toml", GATE.replace('min-human = "H1"\nmin-ai = "A1"\n', "")); r.commit("wip")
show("still judged by the base's rules", r.ais("lint", "--declare-from", desc(D())))
print("--- T7 rules tightened on main after the branch forked")
r = base_repo("g7"); r.git("switch", "-q", "-c", "pr"); r.write("doc.md", "x\ny\n"); r.commit("wip")
show("before tightening", r.ais("lint", "--declare-from", desc(D("Tiny"))))
r.git("switch", "-q", "main"); r.write(".github/aisignoff-gate.toml", GATE.replace('path = "**"\nmin-tier = 0', 'path = "**"\nmin-tier = 3')); r.commit("tighten" + decl("G0"))
r.git("switch", "-q", "pr")
show("after tightening (tip's rules)", r.ais("lint", "--declare-from", desc(D("Tiny"))))
print("--- T8/T9 newer gate format, unknown rule kind, unknown key in a rule")
for tag, g in (("version = 2", GATE.replace("version = 1", "version = 2")), ("unknown kind [[deploy]]", GATE + '[[deploy]]\npath = "**"\n'),
               ("unknown key in a rule", GATE + '[[review]]\npath = "x/**"\nmax-findings = "minor"\n'), ("no ** review rule", GATE.replace('[[review]]\npath = "**"', '[[review]]\npath = "./**"'))):
    r = base_repo("g8", g)
    show(f"{tag}: plain lint on main", r.ais("lint"))
    pr(r, None, path="doc.md")
    show(f"{tag}: plain lint on the branch", r.ais("lint"))
    show(f"{tag}: lint --declare-from", r.ais("lint", "--declare-from", desc(D())))
    show(f"{tag}: report --json --declare-from", r.ais("report", "--json", "--declare-from", desc(D())), 1)
    show(f"{tag}: diff main --declare-from", r.ais("diff", "main", "--declare-from", desc(D())), 1)
print("--- T2 a broken gate file lands; then a pull request repairs it")
r = base_repo("g2")
r.git("switch", "-q", "-c", "break"); r.write(".github/aisignoff-gate.toml", GATE + "[[reviw]]\npath = 3\n"); r.commit("wip")
show("the pull request that breaks the gate file (checked with the base's rules)", r.ais("lint", "--declare-from", desc(D())), 4)
r.git("switch", "-q", "main"); r.git("merge", "-q", "--no-ff", "-m", "Break (#1)\n\n" + D(), "break")
show("plain lint on main after it landed", r.ais("lint"))
r.git("switch", "-q", "-c", "repair"); r.write(".github/aisignoff-gate.toml", GATE); r.commit("wip")
show("the pull request that repairs it", r.ais("lint", "--declare-from", desc(D())), 4)
show("  with --allow-protected-change", r.ais("lint", "--declare-from", desc(D()), "--allow-protected-change"), 4)
