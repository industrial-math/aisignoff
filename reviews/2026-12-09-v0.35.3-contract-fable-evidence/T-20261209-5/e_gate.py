"""The gate (contract section 10, docs/gate.md): each test builds a history repository whose main has a gate file,
a feature branch with a change, and runs lint --declare-from DESC --author Jane --base main.
The organisation's default is served by a fake gh (fakebin/gh) from $FAKE_ORG_GATE: no network."""
import os, sys
sys.path.insert(0, "/tmp/contract-review/T-20261209-5")
import lib
from lib import *
HERE = Path("/tmp/contract-review/T-20261209-5")
lib.ENV["PATH"] = f"{HERE / 'fakebin'}:{lib.ENV['PATH']}"
RANK = '''
[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "6"
tier = { medium = 2, high = 3 }
[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "5"
tier = { high = 2 }
[[model]]
name = "GPT Sol"
vendor = "OpenAI"
version = "6.2"
tier = { medium = 1, high = 2, xhigh = 3 }
default-effort = "xhigh"
'''
CATCH = '[[develop]]\npath = "**"\nmin-tier = 0\n[[review]]\npath = "**"\n'
def desc(gen="G2", writer="Claude Opus 6 (Anthropic) [effort=high]", human="H1", ai="A1",
         reviewer="GPT Sol 6.2 (OpenAI) [effort=high], new session without the generating conversation", findings="none"):
    t = f"T\n\nAI-Generation: {gen}\n"
    if writer: t += f"Assisted-by: {writer}\n"
    t += f"Human-Review: {human}\nReviewed-by: Jane\nAI-Review: {ai}\n"
    if reviewer and ai != "A0": t += f"AI-Reviewed-by: {reviewer}\nAI-Review-Findings: {findings}\n"
    return t
N = [0]
def case(title, gate_main, change=None, gate_branch=None, d=None, org=None, remote=True, base="main", extra=()):
    N[0] += 1
    repo = new_repo(f"gate{N[0]}")
    if remote:
        git(repo, "remote", "add", "origin", "https://github.com/acme/repo.git")
    files = {"SIGNOFF.toml": "version = 4\n[history]\nenabled = true\n", "src/a.py": "1\n", "src/sub/b.py": "1\n", "doc/x.md": "1\n"}
    if gate_main is not None:
        files[".github/aisignoff-gate.toml"] = gate_main
    commit(repo, "init\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n", files)
    git(repo, "checkout", "-q", "-b", "feat")
    ch = dict(change or {"src/a.py": "1\n2\n"})
    if gate_branch is not None:
        ch[".github/aisignoff-gate.toml"] = gate_branch
    commit(repo, "wip", ch)
    p = HERE / "repos" / f"gate{N[0]}.md"; p.write_text(d or desc())
    if org is not None:
        (HERE / "repos" / f"org{N[0]}.toml").write_text(org)
        lib.ENV["FAKE_ORG_GATE"] = str(HERE / "repos" / f"org{N[0]}.toml")
    else:
        lib.ENV.pop("FAKE_ORG_GATE", None)
    args = ["lint", "--declare-from", str(p), "--author", "Jane"] + (["--base", base] if base else []) + list(extra)
    code, out, err = run(repo, *args)
    lines = [l for l in (out + err).splitlines() if l.startswith(("✗", "aisignoff", "!")) and "cover no line" not in l]
    print(f"[{N[0]}] {title}\n    exit {code}" + "".join(f"\n    {l[:260]}" for l in lines))
    return code
V = 'version = 1\ninherit = false\n'
# --- file format
case("unknown top-level key", V + "colour = 1\n" + CATCH)
case("unknown key in a rule", V + CATCH + 'max-tier = 3\n')
case("unknown rule kind [[deny]]", V + CATCH + '[[deny]]\npath = "**"\n')
case("version = 2", 'version = 2\ninherit = false\n' + CATCH)
case("catch-all written './**' (same glob as '**' in SIGNOFF.toml)", V + '[[develop]]\npath = "./**"\n[[review]]\npath = "./**"\n')
case("catch-all written as list ['**/*']", V + '[[develop]]\npath = ["**/*"]\n[[review]]\npath = ["**/*"]\n')
# --- order, last matching rule
case("order: ** H0 then src/** H2; declares H1 on src/a.py -> must fail", V + CATCH + 'min-human = "H0"\n[[review]]\npath = "src/**"\nmin-human = "H2"\n[[develop]]\npath="**"\n')
case("order: src/** H2 then ** H0; declares H1 -> last matching (**) counts -> pass", V + '[[develop]]\npath = "**"\n[[review]]\npath = "src/**"\nmin-human = "H2"\n[[review]]\npath = "**"\nmin-human = "H0"\n')
case("glob 'src/*' doesn't reach src/sub/b.py (H2 there) -> pass", V + CATCH + '[[review]]\npath = "src/*"\nmin-human = "H2"\n', change={"src/sub/b.py": "1\n2\n"})
case("glob 'src' (a folder name, no glob) H2 on src/a.py", V + CATCH + '[[review]]\npath = "src"\nmin-human = "H2"\n')
case("description is judged by the ** rule: '**' min-human H2, src/** H0, change only src -> ?", V + '[[develop]]\npath = "**"\n[[review]]\npath = "**"\nmin-human = "H2"\n[[review]]\npath = "src/**"\nmin-human = "H0"\n')
# --- min-tier, tier-diff, min-ai
case("min-tier {A2 = 3}: A2 by GPT Sol high (tier 2) -> fail", V + RANK + CATCH + 'min-tier = { A2 = 3 }\n', d=desc(ai="A2"))
case("min-tier {A2 = 3}: A1 by GPT Sol high (tier 2) -> pass (A1 not given: 0)", V + RANK + CATCH + 'min-tier = { A2 = 3 }\n')
case("tier-diff 0: writer Opus 6 high (3), reviewer GPT high (2) -> fail", V + RANK + CATCH + 'tier-diff = 0\n')
case("tier-diff -1: writer 3, reviewer 2 -> pass", V + RANK + CATCH + 'tier-diff = -1\n')
case("min-ai A1, declares A0 -> fail", V + RANK + CATCH + 'min-ai = "A1"\n', d=desc(ai="A0"))
case("min-human H2 on **, declares H1 -> fail", V + RANK + CATCH + 'min-human = "H2"\n')
case("develop min-tier 3 for src: writer Opus 6 medium (2) -> fail", V + RANK + CATCH + '[[develop]]\npath = "src/**"\nmin-tier = 3\n', d=desc(writer="Claude Opus 6 (Anthropic) [effort=medium]", reviewer="GPT Sol 6.2 (OpenAI) [effort=xhigh], new session"))
# --- names
case("writer not in the ranking -> fail", V + RANK + CATCH, d=desc(writer="Gemini 3 (Google) [effort=high]"))
case("writer effort not listed (low) -> fail", V + RANK + CATCH, d=desc(writer="Claude Opus 6 (Anthropic) [effort=low]"))
case("reviewer without effort: default-effort xhigh (3) vs writer 3, tier-diff 0 -> pass", V + RANK + CATCH, d=desc(reviewer="GPT Sol 6.2 (OpenAI), new session"))
case("writer without effort, no default-effort: smallest (2); reviewer GPT high 2 -> pass", V + RANK + CATCH, d=desc(writer="Claude Opus 6 (Anthropic)"))
case("A2: writer Opus 6, reviewer Opus 5 (another version of the same model) -> fail", V + RANK + CATCH, d=desc(ai="A2", reviewer="Claude Opus 5 (Anthropic) [effort=high], new session"))
case("A2: writer Opus 6.1 matched by '6' entry; reviewer GPT Sol 6.2.1 xhigh -> pass", V + RANK + CATCH, d=desc(ai="A2", writer="Claude Opus 6.1 (Anthropic) [effort=high]", reviewer="GPT Sol 6.2.1 (OpenAI) [effort=xhigh], new session"))
case("A2: reviewer GPT Sol 6.3 (not 6.2) -> not in ranking -> fail", V + RANK + CATCH, d=desc(ai="A2", reviewer="GPT Sol 6.3 (OpenAI) [effort=high], new session"))
# --- whose rules: a pull request that loosens the gate
STRICT = V + CATCH + 'min-human = "H2"\n'
LOOSE = V + CATCH + 'min-human = "H0"\n'
case("PR loosens the gate (main: H2; branch: H0), declares H1 -> must fail", STRICT, gate_branch=LOOSE)
case("same, without --base", STRICT, gate_branch=LOOSE, base=None)
case("PR adds the first gate file (main has none), declares H1 under its own H2 -> base has no rules", None, gate_branch=STRICT)
# --- organisation default via fake gh
ORG = 'version = 1\n[[model]]\nname = "Claude Opus"\nvendor = "Anthropic"\nversion = "6"\ntier = 3\n[[develop]]\npath = "**"\nmin-tier = 0\n[[develop]]\npath = "src/**"\nmin-tier = 5\n[[review]]\npath = "**"\nmin-human = "H2"\n'
case("org: develop src min-tier 5; repo (inherit) develop ** 0 later -> repo rule counts -> pass on tier; org ** min-human H2 replaced by repo ** review", 'version = 1\n' + CATCH, org=ORG)
case("org ** review min-human H2, repo has only develop rules -> H2 applies -> fail", 'version = 1\n[[develop]]\npath = "**"\n', org=ORG)
case("org model Claude Opus 6 (Anthropic) tier 3; repo 'Claude Opus' v6 WITHOUT vendor tier 0, develop ** min-tier 1 -> repo's replaces? (writer tier 0 -> fail)", 'version = 1\n[[model]]\nname = "Claude Opus"\nversion = "6"\ntier = 0\n[[develop]]\npath = "**"\nmin-tier = 1\n[[review]]\npath = "**"\n', org=ORG)
case("same with vendor = 'Anthropic' in the repo's model -> replaced (fail expected)", 'version = 1\n[[model]]\nname = "Claude Opus"\nvendor = "Anthropic"\nversion = "6"\ntier = 0\n[[develop]]\npath = "**"\nmin-tier = 1\n[[review]]\npath = "**"\n', org=ORG)
case("inherit = 'required', org file 404 -> exit 2", 'version = 1\ninherit = "required"\n' + CATCH, org=None)
case("inherit = true, org file 404 -> no default", 'version = 1\ninherit = true\n' + CATCH, org=None)
case("inherit = 'required', no remote -> exit 2?", 'version = 1\ninherit = "required"\n' + CATCH, org=None, remote=False)
case("org default has an unknown key, repo inherit = true -> exit 2", 'version = 1\n' + CATCH, org='version = 1\nfoo = 1\n')
