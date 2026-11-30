#!/usr/bin/env python3
"""Probe: every key must be understood (contract 4.2.2, 4.2.3, 4.4.2, D2), requires-aisignoff, version.
Usage: python3 keys_probe.py /path/to/aisignoff"""
import os, shutil, subprocess, sys
from pathlib import Path

A = sys.argv[1]
BASE = Path(__file__).resolve().parent / "keys"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@b",
           GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@b")


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], env=ENV, capture_output=True, text=True, check=True).stdout


def repo(name, signoff, records=None):
    d = BASE / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    git(d, "init", "-q", "-b", "main")
    (d / "a.py").write_text("x = 1\n")
    (d / "SIGNOFF.toml").write_text(signoff)
    for rel, text in (records or {}).items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "init")
    return d


def run(d, *args):
    r = subprocess.run([A, "--root", str(d), *args], env=ENV, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip().replace("\n", " | ")


ANN = '\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H2"\nAI-Review = "A0"\nReviewed-by = "J"\n'
HIST = '\n[history]\nenabled = true\ndefault-branch = "main"\n'


def case(label, signoff, expect_code, expect_text=None, records=None, cmd=("lint",)):
    d = repo(label, signoff, records)
    code, out = run(d, *cmd)
    ok = code == expect_code and (expect_text is None or expect_text.lower() in out.lower())
    print(f"[{'OK ' if ok else 'BAD'}] {label}: expected exit {expect_code}"
          f"{' mentioning ' + repr(expect_text) if expect_text else ''}; observed exit {code}: {out[:260]}")


V = "version = 4\n"
case("top-unknown", V + "colour = 1\n" + ANN, 2, "colour")
case("top-unknown-dotted", V + "policy.x = 1\n" + ANN, 2, "x")
case("history-unknown", V + ANN + HIST + "colour = 1\n", 2, "colour")
case("review-unknown", V + ANN + '\n[review]\ndir = "reviews"\ncolour = 1\n', 2, "colour")
case("policy-unknown-gen", V + ANN + '\n[policy]\nG4 = { human = "H1" }\n', 2, "G4")
case("policy-unknown-inner", V + ANN + '\n[policy]\n"*" = { human = "H1", colour = "x" }\n', 2, "colour")
case("policy-lowercase-g", V + ANN + '\n[policy]\ng3 = { human = "H1" }\n', 2, "g3")
case("annotations-unknown", V + ANN + 'colour = "x"\n', 2, "colour")
case("annotations-nested-table", V + ANN + '[annotations.extra]\nx = 1\n', 2, "extra")
case("commits-unknown", V + ANN + HIST + '\n[[commits]]\ncommit = "abcd123"\nHuman-Review = "H2"\nReviewed-by = "J"\ncolour = 1\n', 2, "colour")
case("attest-unknown", V + ANN + HIST + '\n[[attestations]]\ncommit = "abcd123"\nHuman-Review = "H2"\nReviewed-by = "J"\ncolour = 1\n', 2, "colour")
REC = '[[attestations]]\ncommit = "abcdef1"\nAI-Review = "A1"\nAI-Reviewed-by = "GPT Sol (OpenAI)"\nAI-Review-Findings = "none"\n'
case("record-top-unknown", V + ANN + HIST, 2, "colour", {"reviews/r.toml": "colour = 1\n" + REC})
case("record-entry-unknown", V + ANN + HIST, 2, "colour", {"reviews/r.toml": REC + "colour = 1\n"})
case("record-entry-human", V + ANN + HIST, 2, "Human-Review",
     {"reviews/r.toml": REC + 'Human-Review = "H2"\n'})
case("record-requires-aisignoff-high", V + ANN + HIST, 2, "requires-aisignoff",
     {"reviews/r.toml": 'requires-aisignoff = "9.0"\n' + REC})
case("record-in-subfolder-unknown-ignored", V + ANN + HIST, 0, None, {"reviews/sub/r.toml": "colour = 1\n" + REC})
# requires-aisignoff
case("requires-higher-named-first", V + 'requires-aisignoff = "9.1"\ncolour = 1\n' + ANN, 2, "9.1")
case("requires-higher-1y", V + 'requires-aisignoff = "1.3"\n[review]\nnewkey = 1\n' + ANN, 2, "1.3")
case("requires-equal", V + 'requires-aisignoff = "0.25.2"\n' + ANN, 0)
case("requires-equal-short", V + 'requires-aisignoff = "0.25"\n' + ANN, 0)
case("requires-lower", V + 'requires-aisignoff = "0.1"\n' + ANN, 0)
case("requires-malformed", V + 'requires-aisignoff = "latest"\n' + ANN, 2, "requires-aisignoff")
case("requires-int", V + 'requires-aisignoff = 1\n' + ANN, 2, "requires-aisignoff")
case("requires-major-only", V + 'requires-aisignoff = "1"\n' + ANN, 2, None)
case("requires-literal-1.y", V + 'requires-aisignoff = "1.y"\n' + ANN, 2, "requires-aisignoff")
case("requires-higher-unknown-in-annotation", V + 'requires-aisignoff = "1.1"\n' + ANN + 'new-key = "x"\n', 2, "1.1")
case("requires-higher-unknown-in-record", V + 'requires-aisignoff = "1.1"\n' + ANN + HIST, 2, "1.1",
     {"reviews/r.toml": REC + "new-key = 1\n"})
case("requires-higher-with-version-5", 'version = 5\nrequires-aisignoff = "2.0"\n' + ANN, 2, "newer")
# version
case("version-5", "version = 5\n" + ANN, 2, "newer")
case("version-3", "version = 3\n" + ANN, 0, "version = 3")
case("version-missing", ANN, 2, "version")
case("version-string", 'version = "4"\n' + ANN, 2, "version")
case("version-float", 'version = 4.0\n' + ANN, 2, "version")
case("version-bool", 'version = true\n' + ANN, 2, "version")
case("version-0", 'version = 0\n' + ANN, 2, "version")
case("version-5-report", "version = 5\n" + ANN, 2, "newer", cmd=("report",))
