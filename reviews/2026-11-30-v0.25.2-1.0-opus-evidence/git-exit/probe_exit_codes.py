#!/usr/bin/env python3
"""Contract 6.2 probe: exit codes 0/1/2/3, and no traceback unless the code is 3.

usage: probe_exit_codes.py /path/to/aisignoff

Each case builds a fresh repository under /tmp/aisignoff-review/git-exit/ec/<case>/, runs one command and
checks the exit code against the set the contract table allows. Prints PASS/FAIL per case with the code
and the last stderr line. A traceback with any code other than 3, or code 3 for an environment problem
(something the user did, not a bug), is a FAIL. Run as a non-root user (chmod 000 must deny reading).
"""
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

AIS = sys.argv[1]
BASE = Path("/tmp/aisignoff-review/git-exit/ec")
if BASE.exists():  # earlier runs left read-only and unreadable folders
    for dirpath, dirnames, filenames in os.walk(BASE):
        for n in dirnames + filenames:
            try:
                os.chmod(os.path.join(dirpath, n), 0o755, follow_symlinks=False)
            except (OSError, NotImplementedError):
                pass
    subprocess.run(["chmod", "-R", "u+rwx", str(BASE)], capture_output=True)
shutil.rmtree(BASE, ignore_errors=True)
BASE.mkdir(parents=True)
(BASE / "gitconfig").write_text("")

ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITHUB_", "AISIGNOFF_"))}
ENV.update(GIT_CONFIG_GLOBAL=str(BASE / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", AISIGNOFF_NO_CACHE="1",
           GIT_AUTHOR_NAME="Dev", GIT_AUTHOR_EMAIL="d@x", GIT_COMMITTER_NAME="Dev", GIT_COMMITTER_EMAIL="d@x",
           LC_ALL="C.UTF-8")

HIST = '''version = 4

[history]
enabled = true
default-branch = "main"

[[annotations]]
path = "**"
AI-Generation = "G3"
Human-Review = "H1"
AI-Review = "A0"
Assisted-by = ["Claude Opus 5.5 (Anthropic)"]
Reviewed-by = ["Dev"]
'''
FILELEVEL = HIST.replace('[history]\nenabled = true\ndefault-branch = "main"\n', "")
DECL = ("AI-Generation: G3\nHuman-Review: H1\nAI-Review: A0\nAssisted-by: Claude Opus 5.5 (Anthropic)\n"
        "Reviewed-by: Dev\n")
RESULTS = []


def git(d, *a, env=None, check=True):
    return subprocess.run(["git", "-C", str(d), *a], check=check, capture_output=True, env=env or ENV).stdout


def repo(name, toml=HIST, files=None, commit=True):
    d = BASE / name
    d.mkdir()
    git(d, "init", "-q", "-b", "main")
    (d / "SIGNOFF.toml").write_text(toml)
    for k, v in (files or {"a.txt": "a\nb\n"}).items():
        p = d / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(v if isinstance(v, bytes) else v.encode())
    if commit:
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "init\n\n" + DECL)
    return d


def run(args, cwd, env=None, shell=False, timeout=60):
    if shell:
        r = subprocess.run(args, cwd=cwd, env=env or ENV, shell=True, capture_output=True, timeout=timeout,
                           executable="/bin/bash")
    else:
        r = subprocess.run([AIS, *args], cwd=cwd, env=env or ENV, capture_output=True, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def check(name, expected, code, out, err, note=""):
    tb = "Traceback (most recent call last)" in err or "Traceback (most recent call last)" in out
    ok = code in expected and not (tb and code != 3)
    last = (err.strip().splitlines() or out.strip().splitlines() or [""])[-1][:160]
    flag = "PASS" if ok else "FAIL"
    code = code
    extra = " +traceback" if tb else ""
    line = f"{flag}  {name}: exit {code} (expected {'/'.join(map(str, sorted(expected)))}){extra} | {last}"
    if note:
        line += f"  [{note}]"
    print(line, flush=True)
    RESULTS.append(ok)


def case(name, expected, args, setup=None, env=None, shell=False, files=None, toml=HIST, note=""):
    d = repo(name.replace(" ", "_").replace("/", "_")[:60], toml=toml, files=files)
    cwd = d
    if setup:
        r = setup(d)
        cwd = r if isinstance(r, Path) else d
    code, out, err = run(args, cwd, env=env, shell=shell)
    check(name, expected, code, out, err, note)
    return d


# ---------------------------------------------------------------- repository states
def no_git_repo(d):
    shutil.rmtree(d / ".git")


case("not a git repo, [history] lint", {0}, ["lint"], no_git_repo, note="documented: warns, file-level")
case("not a git repo, [history] report", {0}, ["report"], no_git_repo, note="documented: warns, file-level")
case("not a git repo, file-level lint", {0}, ["lint"], no_git_repo, toml=FILELEVEL)


def empty_repo(d):
    shutil.rmtree(d / ".git")
    git(d, "init", "-q", "-b", "main")


case("empty repo (no commits) lint", {0, 1}, ["lint"], empty_repo)
case("empty repo (no commits) report --json", {0}, ["report", "--json"], empty_repo)
case("empty repo (no commits) badge", {0}, ["badge", "--out", "b"], empty_repo)
case("empty repo (no commits) diff HEAD", {2}, ["diff", "HEAD"], empty_repo)


def detached(d):
    git(d, "commit", "-q", "--allow-empty", "-m", "two\n\n" + DECL)
    git(d, "checkout", "-q", "--detach", "HEAD~1")


case("detached HEAD lint", {0}, ["lint"], detached)


def unborn_other_branch(d):
    git(d, "symbolic-ref", "HEAD", "refs/heads/nothing-here")


case("HEAD on an unborn branch, main has commits: lint", {0, 1, 2}, ["lint"], unborn_other_branch)
case("default-branch names a missing branch", {2}, ["lint"], toml=HIST.replace('"main"', '"nope"'))
case("default-branch missing: report", {2}, ["report"], toml=HIST.replace('"main"', '"nope"'))
case("default-branch missing: badge", {2}, ["badge", "--out", "b"], toml=HIST.replace('"main"', '"nope"'))


def bare(d):
    git(BASE, "clone", "-q", "--bare", str(d), str(d) + ".git")
    return Path(str(d) + ".git")


case("bare repository (cwd), lint", {1, 2}, ["lint"], bare, note="no .git: linted as a plain folder (its git internals)")


def shallow(d):
    git(d, "commit", "-q", "--allow-empty", "-m", "two\n\n" + DECL)
    git(BASE, "clone", "-q", "--depth", "1", "file://" + str(d), str(d) + "-shallow")
    return Path(str(d) + "-shallow")


case("shallow clone lint", {2}, ["lint"], shallow, note="docs/history.md: lint fails; 6.2: an environment problem is 2")
case("--root is a file", {2}, ["--root", "a.txt", "lint"])
case("--root does not exist", {2}, ["--root", "nope", "lint"])
case("--root does not exist, report", {2}, ["--root", "nope", "report"])
case("--root is a file, init", {2}, ["--root", "a.txt", "init"])


def corrupt_head_object(d):
    sha = git(d, "rev-parse", "HEAD").decode().strip()
    obj = d / ".git" / "objects" / sha[:2] / sha[2:]
    obj.chmod(0o644)
    obj.write_bytes(b"garbage")


case("HEAD commit object corrupt", {2}, ["lint"], corrupt_head_object)


def bad_head_file(d):
    (d / ".git" / "HEAD").write_text("ref: refs/heads/\n")


case(".git/HEAD names no branch (git: unborn)", {0, 2}, ["lint"], bad_head_file, note="git itself reads this HEAD as unborn")

# ---------------------------------------------------------------- git missing
NOGIT = {**ENV, "PATH": "/nonexistent"}
case("git missing from PATH, [history] lint", {2}, ["lint"], env=NOGIT)
case("git missing from PATH, report", {2}, ["report"], env=NOGIT)
case("git missing from PATH, diff", {2}, ["diff", "HEAD"], env=NOGIT)
case("git missing from PATH, badge", {2}, ["badge", "--out", "b"], env=NOGIT)
case("git missing from PATH, file-level lint (git repo)", {0, 2}, ["lint"], env=NOGIT, toml=FILELEVEL,
     note="contract: commands that don't read history run with any git; a repo needs git for .gitignore")
case("git missing from PATH, attest -H", {0, 2}, ["attest", "a.txt", "-H", "H2", "--reviewed-by", "Dev"], env=NOGIT,
     toml=FILELEVEL)
case("git missing from PATH, init in a git repo", {0, 2}, ["init"], env=NOGIT,
     setup=lambda d: (d / "SIGNOFF.toml").unlink())
case("git missing from PATH, guide", {0}, ["guide", "--role", "dev"], env=NOGIT)

# ---------------------------------------------------------------- SIGNOFF.toml
def toml_bytes(data):
    def s(d):
        (d / "SIGNOFF.toml").write_bytes(data)
    return s


case("SIGNOFF.toml not UTF-8", {2}, ["lint"], toml_bytes(HIST.encode().replace(b'"Dev"', b'"D\xe9v"')))
case("SIGNOFF.toml not UTF-8, report", {2}, ["report"], toml_bytes(HIST.encode().replace(b'"Dev"', b'"D\xe9v"')))
case("SIGNOFF.toml invalid TOML", {2}, ["lint"], toml_bytes(b"version = 4\n[history\n"))
case("SIGNOFF.toml with UTF-8 BOM", {0, 2}, ["lint"], toml_bytes(b"\xef\xbb\xbf" + HIST.encode()))
case("SIGNOFF.toml version = 5", {2}, ["lint"], toml_bytes(HIST.replace("version = 4", "version = 5").encode()))
case("SIGNOFF.toml NUL byte", {2}, ["lint"], toml_bytes(HIST.encode() + b"\x00"))


def toml_dir(d):
    (d / "SIGNOFF.toml").unlink()
    (d / "SIGNOFF.toml").mkdir()


case("SIGNOFF.toml is a directory", {2}, ["lint"], toml_dir)


def toml_unreadable(d):
    (d / "SIGNOFF.toml").chmod(0)


case("SIGNOFF.toml unreadable (chmod 0)", {2}, ["lint"], toml_unreadable)


def toml_broken_link(d):
    (d / "SIGNOFF.toml").unlink()
    (d / "SIGNOFF.toml").symlink_to("nowhere.toml")


case("SIGNOFF.toml broken symlink", {2}, ["lint"], toml_broken_link)


def toml_missing(d):
    (d / "SIGNOFF.toml").unlink()


case("SIGNOFF.toml missing: lint", {1}, ["lint"], toml_missing, note="by design: no declarations")
case("SIGNOFF.toml missing: report", {0}, ["report"], toml_missing, note="by design")
case("SIGNOFF.toml missing: annotate (creates it)", {0}, ["annotate", "a.txt", "-g", "G0", "-H", "H1", "-a", "A0",
                                             "--reviewed-by", "Dev"], toml_missing)
case("SIGNOFF.toml missing: badge --commits (needs none)", {0}, ["badge", "--commits", "--out", "b"], toml_missing)

# ---------------------------------------------------------------- record files
def record(data, name="reviews/r.toml", kind="file"):
    def s(d):
        p = d / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if kind == "dir":
            p.mkdir()
        elif kind == "link":
            p.symlink_to("nowhere.toml")
        else:
            p.write_bytes(data)
            if kind == "unreadable":
                p.chmod(0)
    return s


GOOD_RECORD = b'[[attestations]]\npath = "a.txt"\nblob = "' + b"0" * 40 + b'"\nAI-Review = "A1"\nAI-Reviewed-by = ["M"]\n'
case("record file not UTF-8", {2}, ["lint"], record(GOOD_RECORD.replace(b'["M"]', b'["M\xe9"]')))
case("record file not UTF-8, report", {2}, ["report"], record(GOOD_RECORD.replace(b'["M"]', b'["M\xe9"]')))
case("record file invalid TOML", {2}, ["lint"], record(b"[[attestations]\n"))
case("record file invalid TOML, report", {2}, ["report"], record(b"[[attestations]\n"))
case("record file invalid TOML, badge", {2}, ["badge", "--out", "b"], record(b"[[attestations]\n"))
case("record file is a directory", {0, 1, 2}, ["lint"], record(b"", kind="dir"))
case("record file unreadable", {2}, ["lint"], record(GOOD_RECORD, kind="unreadable"))
case("record file broken symlink", {1, 2}, ["lint"], record(b"", kind="link"))
case("record file wrong types (path = 3)", {2}, ["lint"], record(b'[[attestations]]\npath = 3\n'))
case("record file top-level array of wrong shape", {2}, ["lint"], record(b'attestations = 5\n'))
case("review folder is a file", {0, 1, 2}, ["lint"], record(b"x", name="reviews"))

# ---------------------------------------------------------------- project files
def unreadable_file(d):
    (d / "a.txt").chmod(0)


case("tracked file unreadable (chmod 0), [history] lint", {2}, ["lint"], unreadable_file)
case("tracked file unreadable, report", {2}, ["report"], unreadable_file)
case("tracked file unreadable, file-level lint", {0, 2}, ["lint"], unreadable_file, toml=FILELEVEL)


def file_became_dir(d):
    (d / "a.txt").unlink()
    (d / "a.txt").mkdir()
    (d / "a.txt" / "inner.txt").write_text("x\n")


case("tracked file replaced by a directory", {0, 1}, ["lint"], file_became_dir)


def broken_link_tracked(d):
    (d / "l").symlink_to("nowhere")
    git(d, "add", "l")
    git(d, "commit", "-q", "-m", "link\n\n" + DECL)


case("tracked broken symlink", {0}, ["lint"], broken_link_tracked)
case("tracked broken symlink, report --json", {0}, ["report", "--json"], broken_link_tracked)


def link_to_dir(d):
    (d / "dir").mkdir()
    (d / "dir" / "x.txt").write_text("x\n")
    (d / "l").symlink_to("dir")
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "link\n\n" + DECL)


case("tracked symlink to a directory", {0}, ["lint"], link_to_dir)


def unreadable_untracked_dir(d):
    (d / "secret").mkdir()
    (d / "secret" / "x").write_text("x")
    (d / "secret").chmod(0)


case("unreadable untracked directory", {0, 1, 2}, ["lint"], unreadable_untracked_dir)
case("binary / latin-1 file content", {0}, ["lint"], files={"a.txt": b"caf\xe9\n\x00\x01\n"})


def latin1_author(d):
    # a legacy commit: Latin-1 bytes in the author name and message and no encoding header, written as a raw
    # object (git commit-tree would convert invalid UTF-8 from Latin-1 by itself)
    parent = git(d, "rev-parse", "HEAD").decode().strip()
    (d / "a.txt").write_text("a\nb\nc\n")
    git(d, "add", "a.txt")
    tree = git(d, "write-tree").decode().strip()
    msg = ("legacy\n\n" + DECL).replace("Reviewed-by: Dev", "Reviewed-by: Jos\xe9").encode("latin-1")
    raw = (f"tree {tree}\nparent {parent}\n".encode() + b"author Jos\xe9 <j@x> 1700000000 +0000\n"
           b"committer Jos\xe9 <j@x> 1700000000 +0000\n\n" + msg)
    sha = subprocess.run(["git", "-C", str(d), "hash-object", "-t", "commit", "-w", "--stdin"], input=raw,
                         capture_output=True, check=True, env=ENV).stdout.decode().strip()
    git(d, "update-ref", "refs/heads/main", sha)


def json_case(name, args, setup):
    """Exit 0, and stdout valid UTF-8 JSON, under each locale (the result mustn't depend on it)."""
    for loc in ("C.UTF-8", "en_US.UTF-8", "C"):
        d = repo((name + "_" + loc).replace(" ", "_").replace("/", "_")[:70])
        setup(d)
        r = subprocess.run([AIS, *args], cwd=d, env={**ENV, "LC_ALL": loc}, capture_output=True)
        err = r.stderr.decode("utf-8", "replace")
        valid = True
        if "--json" in args and r.returncode == 0:
            try:
                import json
                json.loads(r.stdout.decode("utf-8"))
            except ValueError as e:
                valid = False
                err += f" | stdout is not valid UTF-8 JSON: {str(e)[:80]}"
        elif r.returncode == 0:
            try:
                r.stdout.decode("utf-8")
            except UnicodeDecodeError as e:
                valid = False
                err += f" | stdout is not UTF-8: {str(e)[:80]}"
        check(f"{name} [LC_ALL={loc}]", {0}, r.returncode if valid else f"{r.returncode}, invalid output",
              r.stdout.decode("utf-8", "replace"), err)


json_case("legacy commit with Latin-1 message, report --json", ["report", "--json"], latin1_author)
json_case("legacy commit with Latin-1 message, report --files", ["report", "--files"], latin1_author)
json_case("legacy commit with Latin-1 message, lint", ["lint"], latin1_author)
json_case("legacy commit with Latin-1 message, diff HEAD~1 --json", ["diff", "HEAD~1", "--json"], latin1_author)
json_case("legacy commit with Latin-1 message, badge --commits", ["badge", "--commits", "--out", "b"], latin1_author)


def non_utf8_name(d):
    (d / os.fsdecode(b"caf\xe9.txt")).write_text("x\n")
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "latin1 name\n\n" + DECL)


json_case("file name not UTF-8, report --json", ["report", "--json"], non_utf8_name)
json_case("file name not UTF-8, report --files", ["report", "--files"], non_utf8_name)
json_case("file name not UTF-8, lint", ["lint"], non_utf8_name)
json_case("file name not UTF-8, diff HEAD~1 --json", ["diff", "HEAD~1", "--json"], non_utf8_name)
json_case("file name not UTF-8, badge", ["badge", "--out", "b"], non_utf8_name)


def undeclared_non_utf8_name(loc):
    d = repo(f"undeclared non-UTF-8 name {loc}".replace(" ", "_"),
             toml=FILELEVEL.replace('path = "**"', 'path = "a.txt"'))
    (d / os.fsdecode(b"caf\xe9.txt")).write_text("x\n")
    r = subprocess.run([AIS, "lint"], cwd=d, env={**ENV, "LC_ALL": loc}, capture_output=True)
    check(f"lint, undeclared file whose name isn't UTF-8 [LC_ALL={loc}]", {1}, r.returncode,
          r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"))


for loc in ("C.UTF-8", "en_US.UTF-8"):
    undeclared_non_utf8_name(loc)

# ---------------------------------------------------------------- outputs that can't be written
def ro_dir(sub):
    def s(d):
        (d / sub).mkdir()
        (d / sub).chmod(0o555)
    return s


case("badge --out names a file", {2}, ["badge", "--out", "a.txt"])
case("badge --out in a read-only directory", {2}, ["badge", "--out", "ro/b"], ro_dir("ro"))
case("badge --out read-only directory itself", {2}, ["badge", "--out", "ro"], ro_dir("ro"))
case("report --html into a read-only directory", {2}, ["report", "--html", "ro/r.html"], ro_dir("ro"))
case("report --html names a directory", {2}, ["report", "--html", "."])
case("report --html parent missing", {0, 2}, ["report", "--html", "nope/deeper/r.html"])


def ro_root(d):
    (d / "SIGNOFF.toml").unlink()
    d.chmod(0o555)


case("init in a read-only directory", {2}, ["init"], ro_root)


def ro_toml(d):
    (d / "SIGNOFF.toml").chmod(0o444)


case("annotate with a read-only SIGNOFF.toml", {2}, ["annotate", "a.txt", "-g", "G0", "-H", "H1", "-a", "A0",
                                                     "--reviewed-by", "Dev"], ro_toml)
case("attest -H with a read-only SIGNOFF.toml", {2}, ["attest", "a.txt", "-H", "H2", "--reviewed-by", "Dev"], ro_toml)
case("attest --to in a read-only directory", {2}, ["attest", "a.txt", "-a", "A1", "--ai-reviewed-by", "M",
                                                   "--findings", "none", "--to", "ro/x.toml"], ro_dir("ro"))
case("attest --to names a directory", {2}, ["attest", "a.txt", "-a", "A1", "--ai-reviewed-by", "M", "--findings", "none", "--to", "reviews"],
     lambda d: (d / "reviews").mkdir())
case("correct with a read-only SIGNOFF.toml", {2}, ["correct", "HEAD", "-H", "H2"], ro_toml)
case("guide --agents-md, AGENTS.md is a directory", {2}, ["guide", "--agents-md"], lambda d: (d / "AGENTS.md").mkdir())
case("guide --agents-md, AGENTS.md not UTF-8", {2}, ["guide", "--agents-md"],
     lambda d: (d / "AGENTS.md").write_bytes(b"caf\xe9\n"))
case("guide --skills into a file", {2}, ["guide", "--skills", "a.txt"])


def ro_git(d):
    (d / ".git" / "aisignoff").mkdir()
    (d / ".git" / "aisignoff").chmod(0o555)


case("cache folder read-only (cache on)", {0}, ["lint"], ro_git, env={**ENV, "AISIGNOFF_NO_CACHE": ""})


def cache_is_file(d):
    (d / ".git" / "aisignoff").write_text("x")


case("cache folder is a file (cache on)", {0}, ["lint"], cache_is_file, env={**ENV, "AISIGNOFF_NO_CACHE": ""})

# ---------------------------------------------------------------- options and inputs
case("diff with a base that doesn't exist", {2}, ["diff", "nope"])
case("diff with a tree as base", {2}, ["diff", "HEAD^{tree}"])
case("lint --base that doesn't exist", {2}, ["lint", "--base", "nope"])
case("--declare-from missing file", {2}, ["report", "--declare-from", "nope.md"])
case("--declare-from a directory", {2}, ["report", "--declare-from", "."])
case("--declare-from not UTF-8", {2}, ["report", "--declare-from", "d.md"],
     lambda d: (d / "d.md").write_bytes(b"- [x] **G3** caf\xe9\n"))
case("ignore-revs-file names a missing file", {2}, ["lint"],
     toml=HIST.replace('default-branch = "main"\n', 'default-branch = "main"\nignore-revs-file = "nope"\n'))
case("ignore-revs-file is a directory", {2}, ["lint"], lambda d: (d / "revsdir").mkdir(),
     toml=HIST.replace('default-branch = "main"\n', 'default-branch = "main"\nignore-revs-file = "revsdir"\n'))
case("ignore-revs-file garbage content (a lint problem)", {1, 2}, ["lint"], lambda d: (d / "revs").write_text("not a sha\n"),
     toml=HIST.replace('default-branch = "main"\n', 'default-branch = "main"\nignore-revs-file = "revs"\n'))
case("ignore-revs-file not UTF-8", {0, 2}, ["lint"], lambda d: (d / "revs").write_bytes(b"# caf\xe9\n"),
     toml=HIST.replace('default-branch = "main"\n', 'default-branch = "main"\nignore-revs-file = "revs"\n'))
case("GITHUB_EVENT_PATH garbage", {0}, ["lint"], lambda d: (d / "ev.json").write_bytes(b"\xff{"),
     env={**ENV, "GITHUB_EVENT_PATH": "ev.json"})
case("GITHUB_EVENT_PATH directory", {0}, ["lint"], env={**ENV, "GITHUB_EVENT_PATH": "."})
case("unknown option", {2}, ["lint", "--nope"])
case("--depth negative", {0, 2}, ["report", "--tree", "--depth", "-1"])
case("--max-files negative", {0, 1, 2}, ["lint", "--max-files", "-1"])

# ---------------------------------------------------------------- output streams and signals
MANY = {f"d{i}/f{j}.txt": f"{i} {j}\n" for i in range(30) for j in range(30)}
case("report --files | head -1 (pipefail)", {0}, f"set -o pipefail; {AIS} report --files | head -1", shell=True,
     files=MANY)
case("report --json | head -1 (pipefail)", {0}, f"set -o pipefail; {AIS} report --json | head -1", shell=True,
     files=MANY)
case("lint | head -1 (pipefail, lint passes)", {0}, f"set -o pipefail; {AIS} lint --strict| head -1", shell=True,
     files=MANY)
case("guide | head -1 (pipefail)", {0}, f"set -o pipefail; {AIS} guide --role dev | head -1", shell=True)
case("report --json > /dev/full", {2}, f"{AIS} report --json > /dev/full", shell=True, files=MANY)
case("report --json > /dev/full, small output (< 8 KiB buffer)", {2}, f"{AIS} report --json > /dev/full", shell=True)
case("lint > /dev/full, small output", {0, 2}, f"{AIS} lint > /dev/full", shell=True, note="0 is ok only if nothing is lost")
case("guide > /dev/full", {2}, f"{AIS} guide --role dev > /dev/full", shell=True)
case("report with stdout closed", {0, 2}, f"{AIS} report >&-", shell=True)


def sigint_case():
    d = repo("sigint", files=MANY)
    for i in range(30):  # some history, so that the run takes a moment
        (d / "d0" / "f0.txt").write_text(f"{i}\n")
        git(d, "commit", "-qam", f"c{i}\n\n" + DECL)
    p = subprocess.Popen([AIS, "report", "--json"], cwd=d, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(0.6)
    p.send_signal(signal.SIGINT)
    out, err = p.communicate(timeout=60)
    code = p.returncode
    tb = "Traceback" in err.decode("utf-8", "replace")
    last = (err.decode("utf-8", "replace").strip().splitlines() or [""])[-1][:160]
    ok = not tb
    print(f"{'PASS' if ok else 'FAIL'}  SIGINT (Ctrl-C) during report: exit {code}{' +traceback' if tb else ''} | {last}"
          "  [contract table has no code for an interrupt; a traceback is the finding]")
    RESULTS.append(ok)


sigint_case()
print(f"\n{RESULTS.count(True)} PASS, {RESULTS.count(False)} FAIL")
