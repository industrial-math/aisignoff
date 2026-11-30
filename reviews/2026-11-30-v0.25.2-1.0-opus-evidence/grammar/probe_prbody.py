#!/usr/bin/env python3
"""Round trip of `aisignoff pr-body --offline`: the printed description, filled in as a person would,
parsed back by `report --json --declare-from`. Usage: probe_prbody.py /path/to/aisignoff"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

AIS = sys.argv[1]
BASE = Path(__file__).resolve().parent / "work-prbody"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")

IMG_TEMPLATE = """## What does this change?

<!-- Describe the change. -->

## AI declaration

<!-- A pull request opened by a bot names the human who reviews it: Responsible person: @login -->

- [ ] **G0** Human: no AI
- [ ] **G1** AI-assisted
- [ ] **G2** AI-generated
- [ ] **G3** AI-autonomous: an agent produced it largely end to end
- [ ] **Claude Opus** (Anthropic)
- [ ] **GPT Sol** (OpenAI)
- [ ] **Other:**
- [ ] **H0** I checked the result as a whole
- [ ] **H1** I ran the tests or reproduced the key results myself
- [ ] **H2** I reviewed it line by line
- [ ] **H3** I validated it independently
- [ ] **A0** No independent AI review
- [ ] **A1** A new AI session, without the generating conversation, checked the final change
- [ ] **A2** A different, capable model did that check and committed a review report. Model and report:
- [ ] **A3** A different, capable model validated it with new evidence, committed with the report. Model and report:

AI-Review-Findings:
"""


def git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, env=ENV, capture_output=True)


def repo(name, template):
    r = BASE / name
    r.mkdir(parents=True)
    git(r, "init", "-q", "-b", "main")
    git(r, "config", "user.name", "Jane Doe")
    git(r, "config", "user.email", "jane@example.org")
    (r / "SIGNOFF.toml").write_text('version = 4\n\n[history]\nenabled = true\n\n[[annotations]]\npath = "**"\n'
                                    'AI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Jane"\nAI-Review = "A0"\n')
    if template:
        (r / ".github").mkdir()
        (r / ".github" / "pull_request_template.md").write_text(template)
    git(r, "add", "-A")
    git(r, "commit", "-qm", "init")
    (r / "new.py").write_text("y = 1\n")
    return r


def pr_body(r, *extra):
    p = subprocess.run([AIS, "pr-body", "--offline", *extra], cwd=r, env=ENV, capture_output=True, text=True)
    return p.stdout, p.stderr.strip()


def parse(r, text, author=None):
    d = BASE / "desc.md"
    d.write_text(text)
    cmd = [AIS, "report", "--json", "--declare-from", str(d)] + (["--author", author] if author else [])
    pr = json.loads(subprocess.run(cmd, cwd=r, env=ENV, capture_output=True, text=True).stdout)["pull_request"]
    return {k: pr.get(k) for k in ("AI-Generation", "Human-Review", "AI-Review", "Assisted-by", "Reviewed-by",
                                   "AI-Reviewed-by", "AI-Review-Findings", "errors")}


def tick(text, *labels):
    for l in labels:
        text = text.replace(f"- [ ] **{l}**", f"- [x] **{l}**", 1)
    return text


def show(name, expected, obs):
    ok = all(obs.get(k) == v for k, v in expected.items() if k != "errors") and (
        ("errors" not in expected) or (bool(obs["errors"]) == bool(expected["errors"])))
    print(f"{'OK      ' if ok else 'MISMATCH'} | {name} | expected: {expected} | observed: {json.dumps(obs)[:600]}")


def main():
    shutil.rmtree(BASE, ignore_errors=True)
    BASE.mkdir(parents=True)
    r0 = repo("fallback", None)
    out, err = pr_body(r0)
    show("P01 fallback as printed -> TODO axes, errors", {"AI-Generation": "TODO", "Human-Review": "TODO", "AI-Review": "A0", "errors": True}, parse(r0, out))
    filled = (out.replace("AI-Generation: TODO", "AI-Generation: G3").replace("Human-Review: TODO", "Human-Review: H1")
              .replace("Reviewed-by: TODO", "Reviewed-by: Jane Doe").replace("Assisted-by: TODO", "Assisted-by: Claude Opus 5.5 (Anthropic)"))
    show("P02 fallback filled in -> valid G3 H1 A0", {"AI-Generation": "G3", "Human-Review": "H1", "AI-Review": "A0", "errors": False}, parse(r0, filled))

    r1 = repo("img", IMG_TEMPLATE)
    out, err = pr_body(r1)
    show("P03 template as printed -> G/H TODO, A0", {"AI-Generation": "TODO", "Human-Review": "TODO", "AI-Review": "A0", "errors": True}, parse(r1, out, "jane"))
    filled = tick(out, "G3", "Claude Opus", "H0", "H1", "A1").replace("AI-Review-Findings:", "AI-Review-Findings: none")
    show("P04 template ticked G3/Opus/H1/A1 -> valid", {"AI-Generation": "G3", "Human-Review": "H1", "AI-Review": "A1",
         "Assisted-by": ["Claude Opus (Anthropic)"], "Reviewed-by": ["jane"], "errors": False}, parse(r1, filled, "jane"))
    out, err = pr_body(r1, "--responsible", "jane")
    print("   pr-body --responsible jane, Responsible line(s):", [l for l in out.splitlines() if "esponsible" in l], "| stderr:", err[:200])
    filled = tick(out, "G3", "Claude Opus", "H1", "A1").replace("AI-Review-Findings:", "AI-Review-Findings: none")
    show("P05 bot PR, --responsible jane, ticked -> Reviewed-by jane, valid", {"Reviewed-by": ["jane"], "errors": False}, parse(r1, filled, "app[bot]"))
    out, err = pr_body(r1, "--bot")
    filled = tick(out, "G3", "Claude Opus", "H1", "A1").replace("AI-Review-Findings:", "AI-Review-Findings: none")
    show("P06 bot PR, --bot placeholder left -> error", {"errors": True}, parse(r1, filled, "app[bot]"))
    out, err = pr_body(r0, "--responsible", "jane")
    filled = (out.replace("AI-Generation: TODO", "AI-Generation: G3").replace("Human-Review: TODO", "Human-Review: H1")
              .replace("Reviewed-by: TODO", "Reviewed-by: jane").replace("Assisted-by: TODO", "Assisted-by: Claude Opus 5.5 (Anthropic)"))
    show("P07 fallback + --responsible jane, bot PR, filled -> valid", {"AI-Generation": "G3", "errors": False}, parse(r0, filled, "app[bot]"))


main()
