"""Evaluation choices of the gate that contract 10 fixes for format 1 ("the keys and their defaults ... how min-tier,
tier-diff ... judge a declaration") and that docs/gate.md doesn't state. Each prints lint --declare-from's verdict."""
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
name = "Flat"
tier = 3
[[develop]]
path = "**"
[[review]]
path = "**"
'''
def run(tag, writer, records, gate=GATE):
    r = Repo("ge"); r.write("SIGNOFF.toml", SIGNOFF_H); r.write(".github/aisignoff-gate.toml", gate); r.write("f.py", "a\n"); r.commit("init" + decl("G0"))
    r.git("switch", "-q", "-c", "pr"); r.write("f.py", "a\nb\n"); r.write("reviews/pr.md", "r\n")
    r.write("reviews/pr.toml", "".join(f'[[attestations]]\ncommit = "self"\nAI-Review = "{l}"\nAI-Reviewed-by = {json.dumps(w)}\nAI-Review-Findings = "none"\n' for l, w in records)); r.commit("wip")
    (HERE / "d.md").write_text(f"AI-Generation: G2\nAssisted-by: {writer}\nHuman-Review: H1\nReviewed-by: Jane\n")
    c, o, e = r.ais("lint", "--declare-from", str(HERE / "d.md"))
    print(f"[exit {c}] {tag}" + "".join(["\n      " + l[:210] for l in (o + e).splitlines() if l.startswith(("✗", "aisignoff"))][:2]))
O = "Claude Opus 6 (Anthropic) [effort=high]"
run("rules without min-tier and tier-diff (defaults); A2 by a tier-1 reviewer of tier-3 content", O, [("A2", "GPT Sol 6 (OpenAI) [effort=low], reviews/pr.md")])
run("names in another case, 'v6', no vendor", "claude opus v6 [EFFORT=HIGH]", [("A2", "gpt sol 6.3 [effort=high], reviews/pr.md")])
run("a model whose tier is one number, with an effort the file never names", O, [("A2", "Flat [effort=turbo], reviews/pr.md")])
run("one entry, two AI-Reviewed-by names? (one record, reviewer line names two models)", O, [("A2", "GPT Sol 6 (OpenAI) [effort=low] and Claude Opus 6 (Anthropic) [effort=high], reviews/pr.md")])
run("two self records: A2 by a tier-1 other model, A1 by the writer's model at tier 3", O, [("A2", "GPT Sol 6 (OpenAI) [effort=low], reviews/pr.md"), ("A1", "Claude Opus 6 (Anthropic) [effort=high], new session, reviews/pr.md")])
run("min-tier as a table that leaves A2 out (needs 0?), tier-diff 1", O, [("A2", "GPT Sol 6 (OpenAI) [effort=high], reviews/pr.md")], GATE + 'min-tier = { A1 = 3 }\ntier-diff = 1\n')
run("negative tier-diff as a table for A2 only", O, [("A2", "GPT Sol 6 (OpenAI) [effort=low], reviews/pr.md")], GATE + 'tier-diff = { A2 = -2 }\n')
