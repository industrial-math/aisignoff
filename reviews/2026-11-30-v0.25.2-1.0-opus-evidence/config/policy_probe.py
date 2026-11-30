#!/usr/bin/env python3
"""Probe: [policy] minimums (levels.md "Minimum levels"; contract 4.1: review levels and policy
minimums are cumulative). Usage: python3 policy_probe.py /path/to/aisignoff"""
import os, shutil, subprocess, sys
from pathlib import Path

A = sys.argv[1]
BASE = Path(__file__).resolve().parent / "policy"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@b",
           GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@b")


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], env=ENV, capture_output=True, text=True, check=True).stdout.strip()


def ann(g, h, a):
    s = f'\n[[annotations]]\npath = "**"\nAI-Generation = "{g}"\nHuman-Review = "{h}"\nAI-Review = "{a}"\nReviewed-by = "J"\n'
    if g not in ("G0", "TODO"):
        s += 'Assisted-by = "Claude Opus (Anthropic)"\n'
    if a in ("A1", "A2", "A3"):
        s += 'AI-Reviewed-by = "GPT Sol (OpenAI), https://example.org/r"\n'
    return s


def run(name, toml, *args, message="init"):
    d = BASE / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    git(d, "init", "-q", "-b", "main")
    (d / "a.py").write_text("x\n")
    (d / "SIGNOFF.toml").write_text(toml)
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", message)
    r = subprocess.run([A, "--root", str(d), "lint", *args], env=ENV, capture_output=True, text=True)
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
    return r.returncode, next((l for l in lines if "✗" in l or "aisignoff lint:" in l), lines[-1] if lines else ""), d


def case(label, policy, g, h, a, expect, history=False, message="init", version=4):
    toml = f"version = {version}\n" + ('\n[history]\ndefault-branch = "main"\n' if history else "") + policy + ann(g, h, a)
    code, msg, _ = run(label.replace(" ", "_")[:40], toml, message=message)
    print(f"[{'OK ' if code == expect else 'BAD'}] {label}: expected exit {expect}; observed exit {code}: {msg[:200]}")


P = '\n[policy]\n"*" = { human = "H1" }\nG3 = { human = "H2", ai = "A1" }\n'
case("* H1: H0 is below", P, "G0", "H0", "A0", 1)
case("* H1: H1 meets", P, "G0", "H1", "A0", 0)
case("* H1: H3 meets (cumulative)", P, "G0", "H3", "A0", 0)
case("G3 H2+A1: H2 A0 is below on ai", P, "G3", "H2", "A0", 1)
case("G3 H2+A1: H3 A3 meets (cumulative)", P, "G3", "H3", "A3", 0)
case("G3 inherits nothing it overrides: H1 is below its H2", P, "G3", "H1", "A1", 1)
case("G2 takes * key by key: H0 below", P, "G2", "H0", "A0", 1)
case("generation TODO: * still applies (H0 below)", P, "TODO", "H0", "A0", 1)
case("a G-specific minimum lower than * overrides it (documented: key by key)",
     '\n[policy]\n"*" = { human = "H2" }\nG3 = { human = "H1" }\n', "G3", "H1", "A0", 0)
case("G1 = {} is allowed and takes *", '\n[policy]\n"*" = { human = "H2" }\nG1 = {}\n', "G1", "H1", "A0", 1)
case("invalid policy level (human = A1)", '\n[policy]\n"*" = { human = "A1" }\n', "G0", "H1", "A0", 2)
case("policy value not a table", '\n[policy]\n"*" = "H1"\n', "G0", "H1", "A0", 2)
case("policy level lowercase h1", '\n[policy]\n"*" = { human = "h1" }\n', "G0", "H1", "A0", 2)
case("ai minimum A2 with A1 below", '\n[policy]\nG0 = { ai = "A2" }\n', "G0", "H1", "A1", 1)
case("version 3: G0 ai A2 is today's A1, annotation A2 is today's A1", '\n[policy]\nG0 = { ai = "A2" }\n', "G0", "H1", "A2", 0, version=3)
# history: a commit that declares G2 H0 against * H1
case("history: commit message G2 H0 below * H1", P, "G0", "H2", "A0", 1, history=True,
     message="c\n\nAI-Generation: G2\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H0\nReviewed-by: J\nAI-Review: A0\n")
case("history: commit message G2 H1 meets * H1", P, "G0", "H2", "A0", 0, history=True,
     message="c\n\nAI-Generation: G2\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: J\nAI-Review: A0\n")
# an attestation raises a line to meet the policy
d = BASE / "attest-raises"
shutil.rmtree(d, ignore_errors=True)
d.mkdir(parents=True)
git(d, "init", "-q", "-b", "main")
(d / "a.py").write_text("x\n")
(d / "SIGNOFF.toml").write_text("version = 4\n\n[history]\ndefault-branch = \"main\"\n" + P + ann("G0", "H2", "A0"))
git(d, "add", "-A")
git(d, "commit", "-q", "-m", "c\n\nAI-Generation: G2\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H0\nReviewed-by: J\nAI-Review: A0\n")
r0 = subprocess.run([A, "--root", str(d), "lint"], env=ENV, capture_output=True, text=True).returncode
subprocess.run([A, "--root", str(d), "attest", "a.py", "-H", "H1", "--reviewed-by", "J"], env=ENV, capture_output=True, cwd=d)
git(d, "commit", "-qam", "attest")
r1 = subprocess.run([A, "--root", str(d), "lint"], env=ENV, capture_output=True, text=True)
print(f"[{'OK ' if (r0, r1.returncode) == (1, 0) else 'BAD'}] attestation H1 lifts a G2 H0 line to meet * H1: expected lint 1 then 0; observed {r0} then {r1.returncode}: {[l for l in r1.stdout.splitlines() if '✗' in l][:1]}")
# a [[commits]] entry below the policy fails even though it owns no checked line
d = BASE / "commits-entry"
shutil.rmtree(d, ignore_errors=True)
d.mkdir(parents=True)
git(d, "init", "-q", "-b", "main")
(d / "a.py").write_text("x\n")
(d / "SIGNOFF.toml").write_text("version = 4\n\n[history]\ndefault-branch = \"main\"\n" + P + ann("G0", "H2", "A0"))
git(d, "add", "-A")
git(d, "commit", "-q", "-m", "c1")
c1 = git(d, "rev-parse", "HEAD")
with open(d / "SIGNOFF.toml", "a") as f:
    f.write(f'\n[[commits]]\ncommit = "{c1}"\nAI-Generation = "G3"\nAssisted-by = "Claude Opus (Anthropic)"\nHuman-Review = "H1"\nReviewed-by = "J"\nAI-Review = "A0"\n')
git(d, "commit", "-qam", "c2")
r = subprocess.run([A, "--root", str(d), "lint"], env=ENV, capture_output=True, text=True)
print(f"[{'OK ' if r.returncode == 1 else 'BAD'}] [[commits]] entry G3 H1 A0 below G3 policy: expected 1; observed {r.returncode}: {[l for l in r.stdout.splitlines() if '✗' in l][:1]}")
# the check before the merge: the base branch's policy applies, a PR can't lower it
d = BASE / "pr-lower"
shutil.rmtree(d, ignore_errors=True)
d.mkdir(parents=True)
git(d, "init", "-q", "-b", "main")
(d / "a.py").write_text("x\n")
(d / "SIGNOFF.toml").write_text("version = 4\n\n[history]\ndefault-branch = \"main\"\n" + '\n[policy]\n"*" = { human = "H2" }\n' + ann("G0", "H2", "A0"))
git(d, "add", "-A"); git(d, "commit", "-q", "-m", "c1"); git(d, "checkout", "-q", "-b", "pr")
(d / "SIGNOFF.toml").write_text((d / "SIGNOFF.toml").read_text().replace('"H2" }', '"H1" }'))
(d / "a.py").write_text("x\ny\n")
git(d, "commit", "-qam", "lower")
(BASE / "desc.md").write_text("PR\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: J\nAI-Review: A0\n")
for extra in ((), ("--allow-policy-change",)):
    r = subprocess.run([A, "--root", str(d), "lint", "--declare-from", str(BASE / "desc.md"), "--base", "main", *extra], env=ENV, capture_output=True, text=True)
    print(f"[{'OK ' if r.returncode == 1 else 'BAD'}] PR lowers * to H1 and declares H1 {' '.join(extra)}: expected 1 (base policy H2 applies); observed {r.returncode}: {[l for l in r.stdout.splitlines() if '✗' in l][:2]}")
