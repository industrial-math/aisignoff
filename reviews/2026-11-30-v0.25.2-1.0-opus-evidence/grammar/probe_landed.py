#!/usr/bin/env python3
"""Probe of the grammar of docs/contract.md 4.3 as read from landed commit messages on the default
branch (`aisignoff report --json` and `aisignoff lint`). Usage: probe_landed.py /path/to/aisignoff

One commit per case adds the file cNN.py with the given message (git commit --cleanup=verbatim).
Prints: name | expected | observed | OK/MISMATCH.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

AIS = sys.argv[1]
BASE = Path(__file__).resolve().parent / "work-landed"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")

OPUS = "Claude Opus 5.5 (Anthropic)"


def body(g="G3", h="H1", a="A1", f="none", extra=""):
    lines = [f"AI-Generation: {g}", f"Assisted-by: {OPUS}", f"Human-Review: {h}", "Reviewed-by: Jane Doe",
             f"AI-Review: {a}"]
    if a != "A0":
        lines.append(f"AI-Reviewed-by: {OPUS}, new session")
    if f is not None:
        lines.append(f"AI-Review-Findings: {f}")
    return "\n".join(lines) + "\n" + extra


def template(a1="A new AI session, without the generating conversation, checked the final change",
             g_ticked=True, h_ticked=True, a1_ticked=True):
    t = lambda b: "x" if b else " "
    return (f"- [ ] **G2** text\n- [{t(g_ticked)}] **G3** text\n- [{t(g_ticked)}] **Claude Opus** (Anthropic)\n"
            f"- [ ] **Other:**\n- [{t(h_ticked)}] **H0** text\n- [{t(h_ticked)}] **H1** text\n"
            f"- [ ] **A0** none\n- [{t(a1_ticked)}] **A1** {a1}\n- [ ] **A2** Model and report:\n\n"
            "AI-Review-Findings: none\n")


CASES = [
    # name, version, message, expected (dict: G/H/A/F/rb, err substring, warn substring in lint output)
    ("L01 valid key lines (control)", 4, "Subject\n\n" + body(), dict(G="G3", H="H1", A="A1", Findings="F0", noerr=True)),
    ("L02 key in the subject line is not read", 4, "AI-Generation: G1\n\n" + body(), dict(G="G3", noerr=True)),
    ("L03 only key in subject -> axis missing", 4, "AI-Generation: G3\n\n" + body().replace("AI-Generation: G3\n", ""),
     dict(G=None, err="no AI-Generation")),
    ("L04 subject paragraph of 2 lines (git %s joins them): 2nd line read as key?", 4,
     "Subject\nAI-Generation: G3\n\n" + body().replace("AI-Generation: G3\n", ""), dict(G="G3")),
    ("L05 CRLF message (verbatim)", 4, ("Subject\n\n" + body()).replace("\n", "\r\n"), dict(G="G3", H="H1", A="A1", Findings="F0", noerr=True)),
    ("L06 findings typo 'AI-Review-Finding:' -> warning, F-", 4, "Subject\n\n" + body(f=None, extra="AI-Review-Finding: none\n"),
     dict(Findings="F-", warn="looks like 'AI-Review-Findings:'")),
    ("L07 invalid findings value -> error", 4, "Subject\n\n" + body(f="high"), dict(err="invalid AI-Review-Findings")),
    ("L08 two findings lines -> most severe", 4, "Subject\n\n" + body(f="minor", extra="- AI-Review-Findings: major\n"), dict(Findings="F2", noerr=True)),
    ("L09 ticked template boxes in a commit message; reviewer = author", 4, "Subject\n\n" + template(), dict(G="G3", H="H1", A="A1", rb=["Jane Doe <jane@example.org>"], noerr=True)),
    ("L10 key lines + ticked boxes -> error", 4, "Subject\n\n" + template() + body(), dict(err="both")),
    ("L11 key lines + template with no box ticked -> no 'both' error expected", 4,
     "Subject\n\n" + template(g_ticked=False, h_ticked=False, a1_ticked=False) + body(), dict(G="G3", H="H1", A="A1", noerr=True)),
    ("L12 v4 landed: ticked A1 'its own work' (v3 template) -> error per contract 4.3", 4,
     "Subject\n\n" + template(a1="The generating session checked its own work"), dict(err="before version 4")),
    ("L13 names only -> declares nothing (baseline)", 4, "Subject\n\nReviewed-by: Jane\nAssisted-by: X\n", dict(G="G0", source="SIGNOFF.toml")),
    ("L14 key lines in fenced block only -> declares nothing", 4, "Subject\n\n```\n" + body() + "```\n", dict(G="G0", source="SIGNOFF.toml")),
    ("L15 v3: key lines A2 -> A1", 3, "Subject\n\n" + body(a="A2", f=None), dict(A="A1")),
    ("L16 v3: old template A1 'its own work' -> A0", 3, "Subject\n\n" + template(a1="The generating session checked its own work"), dict(A="A0")),
    ("L17 lone empty level 'Human-Review:' -> TODO error", 4, "Subject\n\n" + body().replace("Human-Review: H1", "Human-Review:"), dict(H="TODO", err="TODO")),
    ("L18 conflicting AI-Generation -> error", 4, "Subject\n\n" + body(extra="AI-Generation: G1\n"), dict(err="conflicting")),
    ("L19 bot-authored squash commit, ticked boxes + 'Responsible person: @jane' -> reviewer jane?", 4,
     "Subject (#7)\n\n" + template() + "\nResponsible person: @jane\n", dict(rb=["jane"], author="dependabot[bot] <bot@example.org>")),
]


def git(repo, *a, inp=None):
    return subprocess.run(["git", "-C", str(repo), *a], check=True, env=ENV, capture_output=True, input=inp)


def main():
    shutil.rmtree(BASE, ignore_errors=True)
    repos = {}
    for v in (3, 4):
        repo = BASE / f"v{v}"
        repo.mkdir(parents=True)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.name", "Jane Doe")
        git(repo, "config", "user.email", "jane@example.org")
        (repo / "SIGNOFF.toml").write_text(
            f'version = {v}\n\n[history]\nenabled = true\n\n[[annotations]]\npath = "**"\n'
            'AI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Jane"\nAI-Review = "A0"\n')
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "init")
        repos[v] = repo
    for n, (name, v, msg, exp) in enumerate(CASES):
        repo = repos[v]
        (repo / f"c{n:02d}.py").write_text(f"x = {n}\n")
        git(repo, "add", "-A")
        who = exp.pop("author", None)
        extra = ["--author", who] if who else []
        git(repo, "commit", "-q", "--cleanup=verbatim", *extra, "-F", "-", inp=msg.encode())
    res = {}
    lint = {}
    for v, repo in repos.items():
        out = subprocess.run([AIS, "report", "--json"], cwd=repo, env=ENV, capture_output=True, text=True).stdout
        for f in json.loads(out)["files"]:
            res[(v, f["path"])] = f
        lint[v] = subprocess.run([AIS, "lint"], cwd=repo, env=ENV, capture_output=True, text=True)
    bad = 0
    for n, (name, v, msg, exp) in enumerate(CASES):
        f = res[(v, f"c{n:02d}.py")]
        obs = {"G": f["AI-Generation"], "H": f["Human-Review"], "A": f["AI-Review"], "Findings": f["Findings"],
               "rb": f["Reviewed-by"], "source": f["source"], "errors": f["errors"]}
        lint_text = lint[v].stdout + lint[v].stderr
        ok = True
        for k, val in exp.items():
            if k == "err":
                ok &= any(val in e for e in obs["errors"])
            elif k == "noerr":
                ok &= not obs["errors"]
            elif k == "warn":
                ok &= any(val in line and f"c{n:02d}" not in "" for line in lint_text.splitlines())
            elif k == "source":
                ok &= obs["source"].startswith(val)
            else:
                ok &= obs.get(k) == val
        bad += not ok
        e = ", ".join(f"{k}={val!r}" for k, val in exp.items())
        errs = json.dumps([x[:120] for x in obs["errors"]]) if obs["errors"] else ""
        print(f"{'OK      ' if ok else 'MISMATCH'} | {name} | expected: {e} | observed: {obs['G']} {obs['H']} {obs['A']} "
              f"{obs['Findings']} rb={obs['rb']} src={obs['source'][:40]!r} {errs}")
    print(f"\n{len(CASES)} cases, {bad} mismatches")
    for v in (3, 4):
        print(f"\n--- lint (version {v}) exit {lint[v].returncode} ---")
        print("\n".join(l for l in (lint[v].stdout + lint[v].stderr).splitlines() if "AI-Review-Finding" in l or "both" in l or "warning" in l.lower() or l.startswith("⚠"))[:3000])


main()
