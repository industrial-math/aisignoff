#!/usr/bin/env python3
"""Contract 2.2 probe, focused: git settings and local state that aisignoff 0.25.2 does not pin.

usage: probe_config_findings.py /path/to/aisignoff

Each check runs the same command on the same repository twice, once with an empty user git config
(GIT_CONFIG_GLOBAL) and once with one setting, and prints PASS when the output and exit code are the same,
FAIL with both otherwise. Repositories live under /tmp/aisignoff-review/git-exit/cf/.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

AIS = sys.argv[1]
BASE = Path("/tmp/aisignoff-review/git-exit/cf")
shutil.rmtree(BASE, ignore_errors=True)
BASE.mkdir(parents=True)

ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITHUB_", "AISIGNOFF_"))}
ENV.update(GIT_CONFIG_NOSYSTEM="1", AISIGNOFF_NO_CACHE="1", LC_ALL="C.UTF-8", GIT_AUTHOR_NAME="Dev",
           GIT_AUTHOR_EMAIL="d@x", GIT_COMMITTER_NAME="Dev", GIT_COMMITTER_EMAIL="d@x")
TOML = '''version = 4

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
DECL = ("AI-Generation: G2\nHuman-Review: H2\nAI-Review: A0\nAssisted-by: Claude Opus 5.5 (Anthropic)\n"
        "Reviewed-by: {who}\n")
FAILS = 0


def config(name, text):
    p = BASE / f"gitconfig-{name}"
    p.write_text(text)
    return {**ENV, "GIT_CONFIG_GLOBAL": str(p)}


PLAIN = config("empty", "")


def git(d, *a, env=None, author=None):
    e = dict(env or PLAIN)
    if author:
        e.update(GIT_AUTHOR_NAME=author, GIT_COMMITTER_NAME=author)
    return subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True, env=e).stdout.decode()


def new_repo(name):
    d = BASE / name
    d.mkdir()
    git(d, "init", "-q", "-b", "main")
    (d / "SIGNOFF.toml").write_text(TOML)
    return d


def commit(d, msg, author=None):
    git(d, "add", "-A")
    git(d, "commit", "-q", "--allow-empty", "-m", msg, author=author)


def run(d, args, env):
    r = subprocess.run([AIS, *args], cwd=d, env=env, capture_output=True)
    try:
        out = r.stdout.decode("utf-8")
    except UnicodeDecodeError:
        out = "[stdout is NOT valid UTF-8] " + r.stdout.decode("utf-8", "surrogateescape")
    return r.returncode, out, r.stderr.decode("utf-8", "backslashreplace")


def summary(out):
    """Levels and names per run of lines from report --json, or diff --json totals, else the text."""
    prefix = ""
    if out.startswith("[stdout is NOT valid UTF-8] "):
        prefix, out = "[stdout is NOT valid UTF-8] ", out[len("[stdout is NOT valid UTF-8] "):]
    try:
        data = json.loads(out)
    except ValueError:
        return out.strip()[:400]
    if "files" in data and isinstance(data["files"], list) and data["files"] and "parts" in data["files"][0]:
        return prefix + "; ".join(f"{f['path']} {p['runs']} {p['AI-Generation']} {p['Human-Review']} "
                                  f"{p['AI-Review']} {[ascii(n) if any(0xdc80 <= ord(c) <= 0xdcff for c in n) else n for n in p['Reviewed-by']]}"
                                  for f in data["files"] for p in f["parts"])
    if "total" in data:
        return json.dumps(data["total"], sort_keys=True)
    return out.strip()[:400]


def same(name, d, args, env, contract="2.2"):
    global FAILS
    a = run(d, args, PLAIN)
    b = run(d, args, env)
    if a[:2] == b[:2]:
        print(f"PASS  {name}: same output (exit {a[0]})")
        return
    FAILS += 1
    print(f"FAIL  {name} (contract {contract}): aisignoff {' '.join(args)}")
    print(f"        empty config : exit {a[0]} | {summary(a[1])[:300]} {a[2].strip()[-200:]}")
    print(f"        with setting : exit {b[0]} | {summary(b[1])[:300]} {b[2].strip()[-200:]}")


# 1. blame.ignoreRevsFile in the user's config, naming a file this repository doesn't have (the setting
#    GitHub's docs suggest, set globally): every git blame dies, although aisignoff passes --ignore-revs-file=
d = new_repo("ignore-revs")
(d / "a.txt").write_text("a\nb\n")
commit(d, "init\n\n" + DECL.format(who="Dev"))
env = config("ignorerevs", "[blame]\n\tignoreRevsFile = .git-blame-ignore-revs\n")
same("user blame.ignoreRevsFile naming a missing file: lint", d, ["lint"], env)
same("user blame.ignoreRevsFile naming a missing file: report --json", d, ["report", "--json"], env)

# 2. i18n.logOutputEncoding: git log re-encodes names and messages; aisignoff decodes them as UTF-8
d = new_repo("log-encoding")
(d / "a.txt").write_text("a\nb\n")
commit(d, "init\n\n" + DECL.format(who="José Ñúñez"), author="Zoë Ärger")
git(d, "switch", "-q", "-c", "f")
(d / "a.txt").write_text("a\nB\n")
commit(d, "edit")
git(d, "switch", "-q", "main")
git(d, "merge", "-q", "--no-ff", "f", "-m", "Merge pull request #1 from x/f\n\n- [x] **G2** AI\n- [x] **Claude** (A)\n"
    "- [x] **H1** I ran the tests\n- [ ] **A1** x\n", author="Zoë Ärger")
env = config("logenc", "[i18n]\n\tlogOutputEncoding = ISO-8859-1\n")
same("user i18n.logOutputEncoding=ISO-8859-1: report --json", d, ["report", "--json"], env)
same("user i18n.logOutputEncoding=ISO-8859-1: report --json [LC_ALL=C]", d, ["report", "--json"],
     {**env, "LC_ALL": "C"})
same("user i18n.logOutputEncoding=ISO-8859-1: report --json [LC_ALL=en_US.UTF-8]", d, ["report", "--json"],
     {**env, "LC_ALL": "en_US.UTF-8"})
same("user i18n.logOutputEncoding=ISO-8859-1: lint", d, ["lint"], env)

# 3. diff.renameLimit: 'diff' (and the check before the merge) find renames with -M under the user's limit
d = new_repo("rename-limit")
for i in range(3):
    (d / f"old{i}.txt").write_text("".join(f"file {i} line {k} with enough text to be similar\n" for k in range(40)))
commit(d, "init\n\n" + DECL.format(who="Dev"))
git(d, "switch", "-q", "-c", "feature")
for i in range(3):
    text = (d / f"old{i}.txt").read_text().replace("line 5 ", "LINE 5 ")
    (d / f"old{i}.txt").unlink()
    (d / f"new{i}.txt").write_text(text)
commit(d, "rename three files")
desc = d.parent / "rename-desc.md"
desc.write_text(DECL.format(who="Dev").replace("H2", "H3"))
env = config("renamelimit", "[diff]\n\trenameLimit = 1\n")
same("user diff.renameLimit=1: diff main --json", d, ["diff", "main", "--json"], env)
same("user diff.renameLimit=1: report --json --base main --declare-from (check before the merge)", d,
     ["report", "--json", "--base", "main", "--declare-from", str(desc)], env)
same("user diff.renameLimit=1: lint --base main --declare-from", d,
     ["lint", "--base", "main", "--declare-from", str(desc)], env)

# 4. a clean filter defined on one machine only (.gitattributes names it; nbstripout, a formatter, ...)
d = new_repo("filter")
(d / ".gitattributes").write_text("*.dat filter=up\n")
(d / "f.dat").write_text("alpha\nbeta\n")
commit(d, "init\n\n" + DECL.format(who="Dev"))
(d / "f.dat").write_text("alpha\nbeta\ngamma\n")  # an uncommitted edit
env = config("filter", '[filter "up"]\n\tclean = tr a-z A-Z\n\tsmudge = cat\n')
same("user-defined filter.up.clean (.gitattributes filter=up): report --json, uncommitted edit", d,
     ["report", "--json"], env)

# 5. grafts: local to a clone, like refs/replace/ (which 0.23 turned off with GIT_NO_REPLACE_OBJECTS)
d = new_repo("grafts")
(d / "a.txt").write_text("a\nb\n")
commit(d, "init\n\n" + DECL.format(who="Dev"))
(d / "a.txt").write_text("a\nB\n")
commit(d, "second\n\n" + DECL.format(who="Dev").replace("H2", "H3"))
graft = BASE / "graftfile"
graft.write_text(git(d, "rev-parse", "HEAD").strip() + "\n")
same("GIT_GRAFT_FILE making HEAD a root commit: report --json", d, ["report", "--json"],
     {**PLAIN, "GIT_GRAFT_FILE": str(graft)})
(d / ".git" / "info").mkdir(exist_ok=True)
shutil.copy(graft, d / ".git" / "info" / "grafts")
a = run(d, ["report", "--json"], PLAIN)
(d / ".git" / "info" / "grafts").unlink()
b = run(d, ["report", "--json"], PLAIN)
if a[:2] == b[:2]:
    print("PASS  .git/info/grafts: same output")
else:
    FAILS += 1
    print("FAIL  .git/info/grafts (contract 2.2, like replace refs): aisignoff report --json")
    print(f"        with grafts    : {summary(a[1])}")
    print(f"        without grafts : {summary(b[1])}")

# controls: settings 0.21-0.23 pinned, which must hold
d = BASE / "log-encoding"
for name, text in (("diff.algorithm=histogram", "[diff]\n\talgorithm = histogram\n"),
                   ("blame.markUnblamableLines", "[blame]\n\tmarkUnblamableLines = true\n"),
                   ("log.showSignature", "[log]\n\tshowSignature = true\n"),
                   ("mailmap.file (names via %an stay unmapped)", None)):
    if text is None:
        mm = BASE / "mailmap"
        mm.write_text("Other <o@x> Zoë Ärger <d@x>\n")
        text = f"[mailmap]\n\tfile = {mm}\n[log]\n\tmailmap = true\n"
    same(f"control {name}: report --json", d, ["report", "--json"], config(name.split()[0], text))
print(f"\n{FAILS} FAIL")
