"""badge --commits vs docs/commands.md#badge: each first-parent commit read as the check before the merge reads
a description; invalid levels; [[commits]] entries; skipped commits.
Usage: python probe_badge_commits.py /path/to/aisignoff"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import Repo, show  # noqa: E402

TOOL = str(Path(sys.argv[1]).resolve())


def badges(r):
    out = Path(r.dir.name) / "b"
    res = r.aisignoff("badge", "--commits", "--out", str(out))
    return {n: json.loads((out / n).read_text())["message"] for n in ("ai-generation.json", "ai-human-review.json", "ai-review.json")}, res


def lint_desc(r, text):
    d = Path(r.dir.name) / "d.md"; d.write_text(text)
    r.git("switch", "-qc", "probe-pr"); r.write("x.txt", "x\n"); r.commit("x", "none")
    res = r.aisignoff("lint", "--declare-from", str(d), "--base", "main")
    r.git("switch", "-q", "main"); r.git("branch", "-qD", "probe-pr")
    return res


cases = [
    ("lower-case level g3 (invalid per §4.3)",
     "AI-Generation: g3\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Rev One\nAI-Review: A0"),
    ("lower-case review level h2 (invalid per §4.3)",
     "AI-Generation: G0\nHuman-Review: h2\nReviewed-by: Rev One\nAI-Review: A0"),
    ("invalid findings value with A1",
     "AI-Generation: G1\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Rev One\nAI-Review: A1\n"
     "AI-Reviewed-by: GPT Sol (OpenAI)\nAI-Review-Findings: high"),
]
for name, msg in cases:
    r = Repo(TOOL)
    try:
        r.write("f.txt", "a\n"); r.commit("base", msg)
        b, res = badges(r)
        lint = lint_desc(r, msg)
        axis = {"g3": "ai-generation.json", "h2": "ai-human-review.json"}.get(next((k for k in ("g3", "h2") if k in name), ""), "")
        if axis:
            show(f"{name}: badge --commits must not count the invalid level as valid (lint exit {lint.returncode})",
                 False, any(t in b[axis] for t in ("G3", "H2")))
        print(f"info {name}: badge --commits -> {b}; stderr={res.stderr.strip()[:160]!r}; "
              f"lint --declare-from exit={lint.returncode} {lint.stdout.strip()[:160]!r}")
    finally:
        r.close()

# [[commits]] entry giving the whole declaration of a commit that declares nothing
r = Repo(TOOL)
try:
    r.write("f.txt", "a\n"); c = r.commit("undeclared", "none")
    r.write("SIGNOFF.toml", (r.root / "SIGNOFF.toml").read_text() +
            f'\n[[commits]]\ncommit = "{c}"\nAI-Generation = "G3"\nAssisted-by = "Claude Opus (Anthropic)"\n'
            'Human-Review = "H2"\nReviewed-by = "Rev One"\nAI-Review = "A0"\n')
    r.commit("correct", "G0H1")
    b, _ = badges(r)
    show("[[commits]] entry declares an undeclared commit (counted, G3 and G0 half each)",
         {"ai-generation.json": "G0 50% · G3 50%"}, {"ai-generation.json": b["ai-generation.json"]})
finally:
    r.close()
