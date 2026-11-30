#!/usr/bin/env python3
"""Probe: path globs of [[annotations]] and exclude, against docs/files.md ("*" stays within a
folder, "**" crosses folders, "**/" also matches no folder, "?" one character, "\\*" "\\?" "\\\\"
literal; last match wins). Usage: python3 glob_probe.py /path/to/aisignoff"""
import json, os, shutil, subprocess, sys
from pathlib import Path

A = sys.argv[1]
BASE = Path(__file__).resolve().parent / "glob"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@b",
           GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@b")
FILES = ["a.py", "src/b.py", "src/deep/c.py", ".hidden", "src/.env", "My File.txt", "ünï/κ.md",
         "x[1].py", "x1.py", "A.PY", "star*.txt", "q?.txt", "back\\slash.txt", "!neg.py", "src/deepc.py"]
DEFAULT = '[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H2"\nAI-Review = "A0"\nReviewed-by = "J"\n'


def ann(pattern):
    return ('\n[[annotations]]\npath = ' + json.dumps(pattern, ensure_ascii=False) +
            '\nAI-Generation = "G1"\nAssisted-by = "T"\nHuman-Review = "H2"\nAI-Review = "A0"\nReviewed-by = "J"\n')


def setup(name, toml):
    d = BASE / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    subprocess.run(["git", "-C", str(d), "init", "-q", "-b", "main"], check=True)
    for f in FILES:
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_text("x\n")
    (d / "SIGNOFF.toml").write_text(toml)
    return d


def matched(pattern):
    d = setup("g", "version = 4\n" + DEFAULT + ann(pattern))
    r = subprocess.run([A, "--root", str(d), "report", "--files", "--json"], env=ENV, capture_output=True, text=True)
    if r.returncode:
        return None, r.stdout + r.stderr
    data = json.loads(r.stdout)
    return sorted(f["path"] for f in data["files"] if f["source"].endswith("[2]")), ""


def case(pattern, expected, note=""):
    got, err = matched(pattern)
    ok = got == sorted(expected) if got is not None else expected is None
    print(f"[{'OK ' if ok else 'BAD'}] path={pattern!r}{' (' + note + ')' if note else ''}: expected {sorted(expected) if expected is not None else 'config error'}; observed {got if got is not None else 'error: ' + err.strip()[:200]}")


case("*.py", ["a.py", "x1.py", "x[1].py", "!neg.py"], "* stays in the root folder")
case("**/*.py", ["a.py", "src/b.py", "src/deep/c.py", "src/deepc.py", "x1.py", "x[1].py", "!neg.py"], "**/ also matches no folder")
case("src/**", ["src/b.py", "src/deep/c.py", "src/.env", "src/deepc.py"])
case("src/*", ["src/b.py", "src/.env", "src/deepc.py"])
case("src/**/c.py", ["src/deep/c.py"])
case("src/deep**", ["src/deep/c.py", "src/deepc.py"], "** inside a name crosses folders, as REUSE")
case("x?.py", ["x1.py"])
case("x[1].py", ["x[1].py"], "no character classes documented: [ ] literal")
case("x[0-9].py", [], "character class not documented: literal, so nothing")
case("star\\*.txt", ["star*.txt"])
case("q\\?.txt", ["q?.txt"])
case("back\\\\slash.txt", ["back\\slash.txt"])
case("src/", [], "trailing slash: a folder pattern is not documented; matches no file")
case("./a.py", ["a.py"], "leading ./ (not documented)")
case("/a.py", [], "leading / (not documented): paths are relative")
case("!neg.py", ["!neg.py"], "no negation: ! literal")
case("A.PY", ["A.PY"], "case-sensitive")
case("a.py", ["a.py"])
case("*", ["a.py", ".hidden", "My File.txt", "x[1].py", "x1.py", "A.PY", "star*.txt", "q?.txt", "back\\slash.txt", "!neg.py"], "dotfiles are matched by *")
case("My File.txt", ["My File.txt"])
case("ünï/*.md", ["ünï/κ.md"])
case("\\a.py", ["a.py"], "backslash before an ordinary char (doc lists only \\* \\? \\\\)")
case("**", FILES)
case("nothing/**", [], "matches no file")

# last match wins, and a list of paths
d = setup("last", "version = 4\n" + DEFAULT + ann("src/**") +
          '\n[[annotations]]\npath = ["src/deep/**", "a.py"]\nAI-Generation = "G0"\nHuman-Review = "H3"\nAI-Review = "A0"\nReviewed-by = "K"\n')
r = subprocess.run([A, "--root", str(d), "report", "--files", "--json"], env=ENV, capture_output=True, text=True)
src = {f["path"]: f["source"] for f in json.loads(r.stdout)["files"]}
exp = {"src/b.py": "SIGNOFF.toml [2]", "src/deep/c.py": "SIGNOFF.toml [3]", "a.py": "SIGNOFF.toml [3]", ".hidden": "SIGNOFF.toml [1]"}
obs = {k: src.get(k) for k in exp}
print(f"[{'OK ' if obs == exp else 'BAD'}] last-match-wins: expected {exp}; observed {obs}")

# an annotation that matches nothing: lint --strict warns (commands.md), plain lint passes
d = setup("nomatch", "version = 4\n" + DEFAULT + ann("nothing/**"))
r1 = subprocess.run([A, "--root", str(d), "lint"], env=ENV, capture_output=True, text=True)
r2 = subprocess.run([A, "--root", str(d), "lint", "--strict"], env=ENV, capture_output=True, text=True)
ok = r1.returncode == 0 and r2.returncode == 1
print(f"[{'OK ' if ok else 'BAD'}] annotation-matching-nothing: expected lint 0 (warning) and lint --strict 1; observed {r1.returncode} / {r2.returncode}: {(r2.stdout + r2.stderr).strip().splitlines()[:2]}")

# exclude uses the same globs
d = setup("exclude", 'version = 4\nexclude = ["src/**", "*.txt"]\n' + DEFAULT)
r = subprocess.run([A, "--root", str(d), "report", "--files", "--json"], env=ENV, capture_output=True, text=True)
paths = sorted(f["path"] for f in json.loads(r.stdout)["files"])
exp = sorted(f for f in FILES if not f.startswith("src/") and not (f.endswith(".txt") and "/" not in f))
print(f"[{'OK ' if paths == exp else 'BAD'}] exclude-globs: expected {exp}; observed {paths}")

# annotate: a glob that matches nothing, a folder, an existing file with glob characters
d = setup("annotate", "version = 4\n" + DEFAULT)
def annotate(*paths, cwd=None):
    r = subprocess.run([A, "--root", str(d), "annotate", *paths, "-g", "G0", "-H", "H2", "-a", "A0", "--reviewed-by", "J"],
                       env=ENV, capture_output=True, text=True, cwd=cwd or d)
    return r.returncode, (r.stdout + r.stderr).strip()
for args, exp_pat, note in ((("nothing/*.py",), "nothing/*.py", "glob matching nothing: accepted silently?"),
                            (("src",), "src/**", "folder becomes folder/**"),
                            (("star*.txt",), "star\\\\*.txt", "existing file with * matched exactly"),
                            (("x[1].py",), "x[1].py", "existing file with brackets")):
    code, out = annotate(*args)
    text = (d / "SIGNOFF.toml").read_text()
    last = [l for l in text.splitlines() if l.startswith("path = ")][-1]
    print(f"[INFO] annotate {args[0]!r} ({note}): exit {code}, wrote {last!r}; output: {out[:160]}")
code, out = annotate("*.py", cwd=d / "src")
text = (d / "SIGNOFF.toml").read_text()
last = [l for l in text.splitlines() if l.startswith("path = ")][-1]
print(f"[{'OK ' if last == 'path = \"src/*.py\"' else 'BAD'}] annotate glob from subfolder: expected path = \"src/*.py\"; observed exit {code} {last!r}")
