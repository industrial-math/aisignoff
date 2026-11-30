#!/usr/bin/env python3
"""Probe: the writing commands init, annotate, attest, correct (contract 4.2.5, 6.1; commands.md).
Usage: python3 write_probe.py /path/to/aisignoff"""
import json, os, shutil, subprocess, sys, tomllib
from pathlib import Path

A = sys.argv[1]
BASE = Path(__file__).resolve().parent / "write"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@b",
           GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@b")
DEFAULT = ('version = 4\n\n[history]\ndefault-branch = "main"\n\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\n'
           'Human-Review = "H2"\nAI-Review = "A0"\nReviewed-by = "J"\n')


def git(d, *a, check=True):
    return subprocess.run(["git", "-C", str(d), *a], env=ENV, capture_output=True, text=True, check=check).stdout.strip()


def repo(name, signoff=DEFAULT, files=None):
    d = BASE / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    git(d, "init", "-q", "-b", "main")
    for rel, text in (files or {"a.py": "one\n", "b.py": "bee\n"}).items():
        p = d / os.fsdecode(rel) if isinstance(rel, bytes) else d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if signoff is not None:
        (d / "SIGNOFF.toml").write_text(signoff)
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "init")
    return d


def run(d, *args, cwd=None):
    r = subprocess.run([A, "--root", str(d), *args], env=ENV, capture_output=True, cwd=cwd or d)
    out = (r.stdout + r.stderr).decode("utf-8", "replace").strip()
    return r.returncode, out.splitlines()[-1] if out else ""


def report(label, ok, expected, observed):
    print(f"[{'OK ' if ok else 'BAD'}] {label}: expected {expected}; observed {observed}")


def size(p):
    return p.stat().st_size if p.exists() else None


# ---------------------------------------------------------------- init
d = repo("init-exists")
before = (d / "SIGNOFF.toml").read_bytes()
code, out = run(d, "init", "--no-agents-md")
report("init on existing SIGNOFF.toml", code == 2 and (d / "SIGNOFF.toml").read_bytes() == before,
       "exit 2, file unchanged", f"exit {code}, unchanged={(d / 'SIGNOFF.toml').read_bytes() == before}: {out[:120]}")
d = repo("init-partial", signoff=None)
code, out = run(d, "init", "-g", "G0", "--no-agents-md")
report("init with only -g", code == 2 and not (d / "SIGNOFF.toml").exists(), "exit 2, nothing written",
       f"exit {code}, exists={(d / 'SIGNOFF.toml').exists()}: {out[:120]}")
d = repo("init-todo", signoff=None)
code, out = run(d, "init", "-g", "TODO", "-H", "TODO", "-a", "TODO", "--history", "--no-agents-md")
data = tomllib.loads((d / "SIGNOFF.toml").read_text())
ok = code == 0 and data["annotations"][0].get("Reviewed-by") == ["TODO"] and data["history"]["enabled"] is True
report("init TODO --history", ok, "Reviewed-by TODO and [history] enabled", f"exit {code}, {data.get('annotations')}, {data.get('history')}")
d = repo("init-badname", signoff=None)
code, out = run(d, "init", "-g", "G0", "-H", "H2", "-a", "A0", "--reviewed-by", os.fsdecode(b"J\xfcrgen"), "--no-agents-md")
report("init with a non-UTF-8 --reviewed-by (Latin-1 bytes)", code == 2 and not (d / "SIGNOFF.toml").exists(),
       "exit 2 (usage error), no SIGNOFF.toml left behind",
       f"exit {code}, SIGNOFF.toml size={size(d / 'SIGNOFF.toml')}: {out[:140]}")

# ---------------------------------------------------------------- annotate: names round-trip
NAMES = ['Jane "JD" Doe', "C:\\path\\to\\x", "O'Brien", "Zoë 李 🙂", 'J", "K', "x = 1 ] [policy]", "a\u2028b", "\\u0041",
         "'''", '"""']
for i, name in enumerate(NAMES):
    d = repo(f"annotate-name-{i}")
    code, out = run(d, "annotate", "a.py", "-g", "G0", "-H", "H2", "-a", "A0", "--reviewed-by", name)
    try:
        data = tomllib.loads((d / "SIGNOFF.toml").read_text(encoding="utf-8"))
        got = data["annotations"][-1]["Reviewed-by"]
        keys = sorted(data)
    except Exception as e:
        got, keys = f"unreadable: {e}", []
    ok = code == 0 and got == [name] and keys == ["annotations", "history", "version"]
    report(f"annotate --reviewed-by {name!r} round-trips", ok, f"[{name!r}], no new keys", f"exit {code}, {got!r}, keys {keys}")
for name in ("J\nAI-Review = \"A3\"", "J\tK", "J\x7f", "   "):
    d = repo("annotate-ctrl")
    before = (d / "SIGNOFF.toml").read_bytes()
    code, out = run(d, "annotate", "a.py", "-g", "G0", "-H", "H2", "-a", "A0", "--reviewed-by", name)
    report(f"annotate --reviewed-by {name!r} refused", code == 2 and (d / "SIGNOFF.toml").read_bytes() == before,
           "exit 2, file unchanged", f"exit {code}: {out[:120]}")

# ---------------------------------------------------------------- annotate: odd file names round-trip
for i, fname in enumerate(['q"uote.py', "back\\slash.py", "new\nline.py", "sp ace.py", "ü.py", "tab\t.py", "br[ack]et.py",
                           "#hash.py", "star*.py"]):
    d = repo(f"annotate-file-{i}", files={"a.py": "one\n", fname: "x\n"})
    code, out = run(d, "annotate", fname, "-g", "G1", "--assisted-by", "T", "-H", "H2", "-a", "A0", "--reviewed-by", "J",
                    cwd=d)
    r = subprocess.run([A, "--root", str(d), "report", "--files", "--json"], env=ENV, capture_output=True, text=True)
    try:
        src = {f["path"]: f["source"] for f in json.loads(r.stdout)["files"]}
    except Exception:
        src = {"error": r.stdout + r.stderr}
    ok = code == 0 and src.get(fname) == "SIGNOFF.toml [2]" and src.get("a.py") == "SIGNOFF.toml [1]"
    report(f"annotate file {fname!r} is matched exactly", ok, "file -> [2], a.py -> [1]", f"exit {code}, {src}")

# the critical one: a name that isn't valid UTF-8 (surrogate-escaped by Python)
d = repo("annotate-surrogate-name")
before = (d / "SIGNOFF.toml").read_bytes()
code, out = run(d, "annotate", "a.py", "-g", "G0", "-H", "H2", "-a", "A0", "--reviewed-by", os.fsdecode(b"J\xfcrgen"))
report("annotate --reviewed-by with Latin-1 bytes (b'J\\xfcrgen')", code == 2 and (d / "SIGNOFF.toml").read_bytes() == before,
       "exit 2, SIGNOFF.toml unchanged", f"exit {code}, SIGNOFF.toml {len(before)} -> {size(d / 'SIGNOFF.toml')} bytes: {out[:120]}")
d = repo("annotate-surrogate-file", files={"a.py": "one\n", b"bad\xff.py": "x\n"})
before = (d / "SIGNOFF.toml").read_bytes()
code, out = run(d, "annotate", os.fsdecode(b"bad\xff.py"), "-g", "G0", "-H", "H2", "-a", "A0", "--reviewed-by", "J", cwd=d)
report("annotate a file named b'bad\\xff.py'", code in (0, 2) and size(d / "SIGNOFF.toml") >= len(before),
       "exit 0 or 2, SIGNOFF.toml not truncated", f"exit {code}, SIGNOFF.toml {len(before)} -> {size(d / 'SIGNOFF.toml')} bytes: {out[:120]}")

# annotate refuses an incomplete or below-policy declaration, leaving the file unchanged
d = repo("annotate-policy", signoff=DEFAULT + '\n[policy]\n"*" = { human = "H3" }\n')
before = (d / "SIGNOFF.toml").read_bytes()
code, out = run(d, "annotate", "a.py", "-g", "G0", "-H", "H2", "-a", "A0", "--reviewed-by", "J")
report("annotate below policy refused", code == 2 and (d / "SIGNOFF.toml").read_bytes() == before, "exit 2, unchanged", f"exit {code}: {out[:120]}")
# annotate appends after an inline annotations array: must not corrupt
d = repo("annotate-inline", signoff='version = 4\nannotations = [{path = "**", AI-Generation = "G0", Human-Review = "H2", AI-Review = "A0", Reviewed-by = "J"}]\n')
before = (d / "SIGNOFF.toml").read_bytes()
code, out = run(d, "annotate", "a.py", "-g", "G0", "-H", "H3", "-a", "A0", "--reviewed-by", "J")
report("annotate with inline annotations array", code == 2 and (d / "SIGNOFF.toml").read_bytes() == before or code == 0,
       "exit 2 and unchanged (or a valid append)", f"exit {code}, unchanged={(d / 'SIGNOFF.toml').read_bytes() == before}: {out[:140]}")
# annotate on a file without a trailing newline ending in a comment
d = repo("annotate-noeol", signoff=DEFAULT + "# trailing comment without newline")
code, out = run(d, "annotate", "a.py", "-g", "G0", "-H", "H3", "-a", "A0", "--reviewed-by", "J")
try:
    n = len(tomllib.loads((d / "SIGNOFF.toml").read_text())["annotations"])
except Exception as e:
    n = f"error {e}"
report("annotate after a final comment without newline", code == 0 and n == 2, "exit 0, 2 annotations", f"exit {code}, {n}")
# annotate a path outside the project
d = repo("annotate-outside")
code, out = run(d, "annotate", "/etc/hostname", "-g", "G0", "-H", "H3", "-a", "A0", "--reviewed-by", "J", cwd=d)
report("annotate a path outside the project", code == 2, "exit 2", f"exit {code}: {out[:100]}")
# annotate a symlink to a folder: becomes the link itself, not link/**
d = repo("annotate-crlf")
(d / "SIGNOFF.toml").write_bytes(DEFAULT.replace("\n", "\r\n").encode())
code, out = run(d, "annotate", "a.py", "-g", "G0", "-H", "H3", "-a", "A0", "--reviewed-by", "J")
raw = (d / "SIGNOFF.toml").read_bytes()
CRLF, LF = bytes([13, 10]), bytes([10])
report("annotate on a CRLF SIGNOFF.toml (layout not covered; informational)", code == 0 and tomllib.loads(raw.decode()) is not None,
       "exit 0, valid TOML", f"exit {code}, CRLF line ends after: {raw.count(CRLF)} of {raw.count(LF)}")

# ---------------------------------------------------------------- attest
d = repo("attest")
blob_a = git(d, "rev-parse", "HEAD:a.py")
head = git(d, "rev-parse", "HEAD")
code, out = run(d, "attest", "a.py", "-H", "H3", "--reviewed-by", 'Q "x" \\ ü', cwd=d)
data = tomllib.loads((d / "SIGNOFF.toml").read_text())
att = data.get("attestations", [{}])[-1]
report("attest -H writes path/blob into SIGNOFF.toml", code == 0 and att.get("blob") == blob_a and att.get("Reviewed-by") == ['Q "x" \\ ü'],
       f"blob {blob_a[:8]}, name round-trips", f"exit {code}, {att}")
for label, args, want in (
        ("attest A1 without --findings refused", ["a.py", "-a", "A1", "--ai-reviewed-by", "GPT Sol (OpenAI)"], 2),
        ("attest A0 refused for a record file", ["a.py", "-a", "A0"], 2),
        ("attest -g refused", ["a.py", "-g", "G1", "-H", "H2", "--reviewed-by", "J"], 2),
        ("attest TODO refused", ["a.py", "-H", "TODO"], 2),
        ("attest invalid --findings", ["a.py", "-a", "A1", "--ai-reviewed-by", "GPT Sol (OpenAI)", "--findings", "huge"], 2),
        ("attest --findings with -H only", ["a.py", "-H", "H2", "--reviewed-by", "J", "--findings", "none"], 2),
        ("attest --at a commit without the file", ["a.py", "-H", "H2", "--reviewed-by", "J", "--at", head + "~0:nonexistent"], 2),
        ("attest --at and --commit together", ["a.py", "-H", "H2", "--reviewed-by", "J", "--at", head, "--commit", head], 2),
        ("attest --to and --signoff together", ["a.py", "-a", "A1", "--ai-reviewed-by", "GPT Sol (OpenAI)", "--findings", "none", "--to", "reviews/x.toml", "--signoff"], 2),
        ("attest --to in a subfolder refused", ["a.py", "-a", "A1", "--ai-reviewed-by", "GPT Sol (OpenAI)", "--findings", "none", "--to", "reviews/sub/x.toml"], 2),
        ("attest --to outside the folder refused", ["a.py", "-a", "A1", "--ai-reviewed-by", "GPT Sol (OpenAI)", "--findings", "none", "--to", "x.toml"], 2),
        ("attest -H with --to refused", ["a.py", "-H", "H2", "--reviewed-by", "J", "--to", "reviews/y.toml"], 2),
        ("attest a missing file", ["nope.py", "-H", "H2", "--reviewed-by", "J"], 2),
        ("attest SIGNOFF.toml itself", ["SIGNOFF.toml", "-H", "H2", "--reviewed-by", "J"], 2),
        ("attest a self-check A1", ["a.py", "-a", "A1", "--ai-reviewed-by", "Claude (Anthropic), self-check", "--findings", "none"], 2),
):
    d = repo("attest-x")
    before = (d / "SIGNOFF.toml").read_bytes()
    code, out = run(d, "attest", *args, cwd=d)
    unchanged = (d / "SIGNOFF.toml").read_bytes() == before and not (d / "reviews").exists()
    report(label, code == want and unchanged, f"exit {want}, nothing written", f"exit {code}, unchanged={unchanged}: {out[:130]}")
# --to an existing file
d = repo("attest-to-existing")
(d / "reviews").mkdir()
KEEP = '# keep me\n[[attestations]]\ncommit = "abcdef1"\nAI-Review = "A1"\nAI-Reviewed-by = "GPT Sol (OpenAI)"\nAI-Review-Findings = "none"\n'
(d / "reviews/r.toml").write_text(KEEP)
code, out = run(d, "attest", "a.py", "-a", "A1", "--ai-reviewed-by", "GPT Sol (OpenAI)", "--findings", "none", "--to", "reviews/r.toml", cwd=d)
report("attest --to an existing file refused", code == 2 and (d / "reviews/r.toml").read_text() == KEEP, "exit 2, file unchanged", f"exit {code}: {out[:120]}")
# A1 record file round-trip
d = repo("attest-record")
code, out = run(d, "attest", "a.py", "-a", "A2", "--ai-reviewed-by", 'GPT "Sol" (OpenAI), https://x.y/r', "--findings", "minor", "--to", "reviews/r.toml", cwd=d)
try:
    rec = tomllib.loads((d / "reviews/r.toml").read_text())["attestations"][0]
except Exception as e:
    rec = str(e)
report("attest A2 into a record file", code == 0 and isinstance(rec, dict) and rec.get("AI-Review-Findings") == "minor",
       "exit 0, valid record", f"exit {code}, {rec}")
# --commit of a commit that is not on the default branch
d = repo("attest-commit-branch")
git(d, "checkout", "-q", "-b", "feature")
(d / "a.py").write_text("one\nfeature\n")
git(d, "commit", "-qam", "feature")
fsha = git(d, "rev-parse", "HEAD")
git(d, "checkout", "-q", "main")
code, out = run(d, "attest", "--commit", fsha, "-H", "H3", "--reviewed-by", "J", cwd=d)
lcode, lout = run(d, "lint")
report("attest --commit of a commit outside the default branch", code == 2 or lcode == 1,
       "refused (doc: 'a commit of the default branch'), or lint fails on it",
       f"attest exit {code} ({out[:80]}); lint exit {lcode} ({lout[:100]})")
# --signoff with A0
d = repo("attest-a0-signoff")
code, out = run(d, "attest", "a.py", "-a", "A0", "--signoff", cwd=d)
report("attest -a A0 --signoff (an attestation that records no review)", code == 2,
       "exit 2 (A0 is no review, attestations only raise)", f"exit {code}: {out[:120]}")
# surrogate name in attest
d = repo("attest-surrogate")
before = (d / "SIGNOFF.toml").read_bytes()
code, out = run(d, "attest", "a.py", "-H", "H3", "--reviewed-by", os.fsdecode(b"J\xfcrgen"), cwd=d)
report("attest -H with a Latin-1 --reviewed-by", code == 2 and (d / "SIGNOFF.toml").read_bytes() == before,
       "exit 2, SIGNOFF.toml unchanged", f"exit {code}, SIGNOFF.toml {len(before)} -> {size(d / 'SIGNOFF.toml')} bytes: {out[:100]}")

# ---------------------------------------------------------------- correct
d = repo("correct")
head = git(d, "rev-parse", "HEAD")
code, out = run(d, "correct", head[:7], "-g", "G2", "--assisted-by", 'Tool "x" \\ ü')
data = tomllib.loads((d / "SIGNOFF.toml").read_text())
c = data.get("commits", [{}])[-1]
report("correct writes a full-hash [[commits]] entry", code == 0 and c.get("commit") == head and c.get("Assisted-by") == ['Tool "x" \\ ü'],
       "full hash, name round-trips", f"exit {code}, {c}")
for label, args in (("correct TODO refused", [head, "-H", "TODO"]),
                    ("correct names without a level", [head, "--reviewed-by", "J"]),
                    ("correct no level", [head]),
                    ("correct an unknown commit", ["deadbeef", "-H", "H2", "--reviewed-by", "J"]),
                    ("correct --findings with A0", [head, "-a", "A0", "--findings", "none"]),
                    ("correct -g G1 without --assisted-by", [head, "-g", "G1"])):
    d = repo("correct-x")
    before = (d / "SIGNOFF.toml").read_bytes()
    code, out = run(d, "correct", *args)
    report(label, code == 2 and (d / "SIGNOFF.toml").read_bytes() == before, "exit 2, unchanged", f"exit {code}: {out[:120]}")
d = repo("correct-surrogate")
head = git(d, "rev-parse", "HEAD")
before = (d / "SIGNOFF.toml").read_bytes()
code, out = run(d, "correct", head, "-H", "H3", "--reviewed-by", os.fsdecode(b"J\xfcrgen"))
report("correct with a Latin-1 --reviewed-by", code == 2 and (d / "SIGNOFF.toml").read_bytes() == before,
       "exit 2, SIGNOFF.toml unchanged", f"exit {code}, SIGNOFF.toml {len(before)} -> {size(d / 'SIGNOFF.toml')} bytes: {out[:100]}")

# attest a folder that contains a file whose name isn't UTF-8 (no odd argument typed)
d = repo("attest-folder-surrogate", files={"src/ok.py": "x\n", b"src/bad\xff.py": "x\n"})
before = (d / "SIGNOFF.toml").read_bytes()
code, out = run(d, "attest", "src", "-H", "H3", "--reviewed-by", "J")
report("attest a folder containing b'src/bad\\xff.py'", code in (0, 2) and size(d / "SIGNOFF.toml") >= len(before),
       "exit 0 or 2, SIGNOFF.toml not truncated", f"exit {code}, SIGNOFF.toml {len(before)} -> {size(d / 'SIGNOFF.toml')} bytes: {out[:100]}")
# an AI review with a Latin-1 name into a new record file
d = repo("attest-record-surrogate")
code, out = run(d, "attest", "a.py", "-a", "A1", "--ai-reviewed-by", os.fsdecode(b"GPT Sol \xff"), "--findings", "none", "--to", "reviews/x.toml")
lcode, lout = run(d, "lint")
report("attest -a with a Latin-1 --ai-reviewed-by into --to reviews/x.toml", code == 2 and not (d / "reviews/x.toml").exists(),
       "exit 2, no record file left", f"exit {code}, reviews/x.toml size={size(d / 'reviews/x.toml')}; lint afterwards exit {lcode}: {lout[:90]}")
