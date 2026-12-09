"""Build static and history scratch repositories, run report --json, report --tree --json and diff --json in many
situations, and collect every key path with the JSON types seen. Saves all outputs to out/."""
import json, sys, collections
sys.path.insert(0, "/tmp/contract-review/T-20261209-5")
from lib import *
OUT = Path("/tmp/contract-review/T-20261209-5/out"); OUT.mkdir(exist_ok=True)
SIG_STATIC = '''version = 4
[[annotations]]
path = "src/**"
AI-Generation = "G3"
Human-Review = "H1"
AI-Review = "A0"
Assisted-by = ["Claude Opus 6 (Anthropic)"]
Reviewed-by = ["Jane"]
[[annotations]]
path = "src/bad.py"
AI-Generation = "G2"
Human-Review = "H1"
AI-Review = "A1"
Reviewed-by = ["Jane"]
[[annotations]]
path = "src/miss.py"
AI-Generation = "G0"
AI-Review = "A0"
[[annotations]]
path = "src/rev.py"
AI-Generation = "G3"
Human-Review = "H1"
AI-Review = "A2"
Assisted-by = ["Claude Opus 6 (Anthropic)"]
Reviewed-by = ["Jane"]
AI-Reviewed-by = ["GPT Sol 6.2 (OpenAI), new session"]
AI-Review-Findings = "minor"
'''
GATE = '''version = 1
inherit = false
[[develop]]
path = "**"
min-tier = 0
[[review]]
path = "**"
min-tier = 0
tier-diff = 0
'''
DECL = "\nAI-Generation: G3\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n"
outputs = {}
def j(repo, tag, *args, stdin=None):
    code, out, err = run(repo, *args, stdin=stdin)
    if code != 0:
        print(f"!! {tag}: exit {code}: {err[:300]}")
        return None
    data = json.loads(out)
    outputs[tag] = data
    (OUT / f"{tag}.json").write_text(out)
    return data

# --- static
s = new_repo("static")
commit(s, "init" + DECL, {"SIGNOFF.toml": SIG_STATIC, "src/a.py": "a\nb\n", "src/bad.py": "x\n", "src/miss.py": "y\n",
                          "src/rev.py": "r\n", "src/bin.dat": b"\x00\x01\x02", "src/empty.txt": "",
                          "src/link": ("symlink", "a.py"), "other/undeclared.py": "u\n"})
j(s, "static_report", "report", "--json")
j(s, "static_tree", "report", "--tree", "--json")
j(s, "static_tree_files", "report", "--tree", "--files", "--json")
git(s, "checkout", "-q", "-b", "feat")
commit(s, "feat" + DECL, {"src/a.py": "a\nb\nc\n", "src/new.py": "n\n"})
(BASE / "desc_ok.md").write_text("Title\n\nAI-Generation: G3\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A1\nAI-Reviewed-by: GPT Sol 6.2 (OpenAI), new session\nAI-Review-Findings: **Minor.**\n")
(BASE / "desc_bad.md").write_text("Title\n\nAI-Generation: TODO\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A1\nAI-Review-Findings: sometimes\n")
j(s, "static_report_decl", "report", "--json", "--declare-from", str(BASE / "desc_ok.md"))
j(s, "static_diff", "diff", "main", "--json")
j(s, "static_diff_decl", "diff", "main", "--json", "--declare-from", str(BASE / "desc_ok.md"))

# --- history
h = new_repo("history")
SIG_H = 'version = 4\n[history]\nenabled = true\n[[annotations]]\npath = "fallback/**"\nAI-Generation = "G0"\nHuman-Review = "H0"\nReviewed-by = ["Jane"]\n'
c1 = commit(h, "init" + DECL, {"SIGNOFF.toml": SIG_H, ".github/aisignoff-gate.toml": GATE, "a.py": "1\n2\n3\n4\n"})
commit(h, "invalid\n\nAI-Generation: g3\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n", {"b.py": "b\n"})
commit(h, "missing\n\nAI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\n", {"c.py": "c\n"})
commit(h, "nothing", {"d.py": "d\n", "fallback/f.py": "f\n"})
commit(h, "units" + DECL, {"bin.dat": b"\x00abc", "empty.txt": "", "link": ("symlink", "a.py")})
commit(h, "middle" + DECL.replace("G3", "G1"), {"a.py": "1\nX\n3\n4\n"})
commit(h, "review", {"reviews/r1.toml": f'version = 1\n[[attestations]]\ncommit = "{c1}"\nAI-Review = "A2"\nAI-Reviewed-by = ["GPT Sol 6.2 (OpenAI), new session"]\nAI-Review-Findings = "minor"\n'})
j(h, "hist_report", "report", "--json")
j(h, "hist_tree", "report", "--tree", "--json")
j(h, "hist_tree_files", "report", "--tree", "--files", "--json")
git(h, "checkout", "-q", "-b", "feat")
commit(h, "feat\n\nAI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\n", {"a.py": "1\nX\n3\n4\n5\n", "e.py": "e\n", "b.py": None} if False else {"a.py": "1\nX\n3\n4\n5\n", "e.py": "e\n"})
(h / "c.py").unlink(); git(h, "add", "-A"); git(h, "commit", "-q", "-m", "remove c")
write(h, {"wip.py": "uncommitted\n"})
j(h, "hist_report_branch", "report", "--json")
j(h, "hist_report_decl", "report", "--json", "--declare-from", str(BASE / "desc_ok.md"), "--author", "Jane")
j(h, "hist_report_decl_bad", "report", "--json", "--declare-from", str(BASE / "desc_bad.md"), "--author", "Jane")
j(h, "hist_tree_decl", "report", "--tree", "--json", "--declare-from", str(BASE / "desc_ok.md"), "--author", "Jane")
j(h, "hist_report_base", "report", "--json", "--declare-from", str(BASE / "desc_ok.md"), "--author", "Jane", "--base", "main")
git(h, "branch", "-q", "other", "main")
j(h, "hist_report_base_other", "report", "--json", "--declare-from", str(BASE / "desc_ok.md"), "--author", "Jane", "--base", "other")
j(h, "hist_diff", "diff", "main", "--json")
j(h, "hist_diff_files", "diff", "main", "--json", "--files")
j(h, "hist_diff_decl", "diff", "main", "--json", "--declare-from", str(BASE / "desc_ok.md"), "--author", "Jane")
j(h, "hist_diff_decl_bad", "diff", "main", "--json", "--declare-from", str(BASE / "desc_bad.md"), "--author", "Jane")
j(h, "hist_diff_opts", "diff", "main", "--json", "-g", "G2", "-H", "H1", "-a", "A0", "--assisted-by", "X 1 (Y)", "--reviewed-by", "Jane")
(h / "wip.py").unlink()
# a review pull request: adds a record file only
git(h, "checkout", "-q", "-b", "rev", "main")
commit(h, "rev2", {"reviews/r2.toml": f'[[attestations]]\npath = "a.py"\nblob = "{git(h, "rev-parse", "main:a.py")}"\nAI-Review = "A1"\nAI-Reviewed-by = ["GPT Sol 6.2 (OpenAI), new session"]\nAI-Review-Findings = "major"\n[[attestations]]\ncommit = "{c1}"\nAI-Review = "A1"\nAI-Reviewed-by = ["GPT Sol 6.2 (OpenAI), new session"]\nAI-Review-Findings = "none"\n'})
j(h, "hist_diff_review", "diff", "main", "--json")
j(h, "hist_report_review_decl", "report", "--json", "--declare-from", str(BASE / "desc_ok.md"), "--author", "Jane")
git(h, "checkout", "-q", "main")
j(h, "hist_report_landed", "report", "--json", "--landed")

# --- collect key paths
paths = collections.defaultdict(lambda: collections.defaultdict(set))
def walk(tag, node, path):
    t = type(node).__name__
    paths[path][t].add(tag.split("_")[0] + ":" + tag)
    if isinstance(node, dict):
        for k, v in node.items():
            walk(tag, v, f"{path}.{k}")
    elif isinstance(node, list):
        for v in node:
            walk(tag, v, f"{path}[]")
for tag, data in outputs.items():
    kind = "diff" if "diff" in tag else "tree" if "tree" in tag else "report"
    if kind == "tree":  # fold children recursion
        def fold(n, p):
            walk(tag, {k: v for k, v in n.items() if k != "children"}, p)
            for c in n.get("children", []):
                fold(c, p + ".children[]" if not p.endswith("children[]") else p)
        fold(data, "tree")
    else:
        walk(tag, data, kind)
for p in sorted(paths):
    print(f"{p:60} {', '.join(f'{t}({len(tags)})' for t, tags in sorted(paths[p].items()))}")
