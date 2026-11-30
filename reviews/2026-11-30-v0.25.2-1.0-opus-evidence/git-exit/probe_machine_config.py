#!/usr/bin/env python3
"""Contract 2.2/2.4 probe: does report/lint/diff output depend on user git config, git env vars, locale, grafts?

usage: probe_machine_config.py /path/to/aisignoff

Builds a repository under /tmp/aisignoff-review/git-exit/mc/ with non-ASCII authors and trailers, a pull
request template commit (H box -> author's name), a rename, a review-folder record, an attestation, a file
with a .gitattributes filter, and an uncommitted edit. Takes `report --json`, `lint` and `diff main~2 --json`
with an empty user config as the baseline, then repeats under each scenario. A scenario whose output
differs from the baseline prints DIFF (a contradiction of contract 2.2 unless it is an input) with the first
differing lines; SAME otherwise.
"""
import difflib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

AIS = sys.argv[1]
BASE = Path("/tmp/aisignoff-review/git-exit/mc")
REPO = BASE / "repo"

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

TRAILER = ("AI-Generation: G2\nHuman-Review: H2\nAI-Review: A0\nAssisted-by: Claude Opus 5.5 (Anthropic)\n"
           "Reviewed-by: José Ñúñez <j@x>\n")

BOXES = """Merge pull request #7 from x/y

## Declaration
- [ ] **G0** Human-written
- [x] **G2** AI-generated, edited
- [x] **Claude Opus 5.5** (Anthropic)
- [ ] **Other:**
- [x] **H1** I ran the tests or reproduced the key results myself
- [ ] **H2** I read every line
"""


def clean_env(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITHUB_", "AISIGNOFF_"))}
    env.update(HOME=str(home), GIT_CONFIG_GLOBAL=str(home / ".gitconfig"), GIT_CONFIG_NOSYSTEM="1",
               AISIGNOFF_NO_CACHE="1", LANG="C.UTF-8", LC_ALL="C.UTF-8", TZ="UTC")
    return env


def g(*args, env=None, author=None):
    e = dict(env or ENV)
    if author:
        e.update(GIT_AUTHOR_NAME=author[0], GIT_AUTHOR_EMAIL=author[1], GIT_COMMITTER_NAME=author[0],
                 GIT_COMMITTER_EMAIL=author[1])
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True, env=e).stdout


def write(name, text, mode="w"):
    p = REPO / name
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        p.write_bytes(text)
    else:
        p.write_text(text)


def commit(msg, author=("Dev", "d@x")):
    g("add", "-A")
    g("commit", "-q", "--allow-empty", "-m", msg, author=author)


shutil.rmtree(BASE, ignore_errors=True)
HOME0 = BASE / "home0"
HOME0.mkdir(parents=True)
(HOME0 / ".gitconfig").write_text("")
ENV = clean_env(HOME0)
REPO.mkdir()
g("init", "-q", "-b", "main")
g("config", "commit.gpgsign", "false")
g("config", "user.name", "Dev")
g("config", "user.email", "d@x")
write("SIGNOFF.toml", TOML)
write("a.txt", "".join(f"line {i}\n" for i in range(1, 21)))
write("dir sp/é ü.txt", "".join(f"uml {i}\n" for i in range(1, 11)))
write("old.txt", "".join(f"keep {i} some reasonably long text so rename detection works\n" for i in range(1, 30)))
write("crlf.txt", b"one\r\ntwo\r\nthree\r\n")
write("filt.dat", "alpha\nbeta\n")
write(".gitattributes", "filt.dat filter=up\n")
commit("init\n\n" + TRAILER, author=("José Ñúñez", "j@x"))
# pull request template commit by an author with a non-ASCII name: H box -> author name
g("switch", "-q", "-c", "feature")
write("a.txt", "".join((f"LINE {i}\n" if i in (3, 4, 5) else f"line {i}\n") for i in range(1, 21)))
write("dir sp/é ü.txt", "".join((f"UML {i}\n" if i == 2 else f"uml {i}\n") for i in range(1, 11)))
commit("edit", author=("Zoë Ärger", "z@x"))
g("switch", "-q", "main")
g("merge", "-q", "--no-ff", "feature", "-m", BOXES, author=("Zoë Ärger", "z@x"))
# a rename with an edit, and an edit of the CRLF file
txt = (REPO / "old.txt").read_text().replace("keep 7 ", "kept 7 ")
(REPO / "old.txt").unlink()
write("new.txt", txt)
write("crlf.txt", b"one\r\nTWO\r\nthree\r\n")
commit("rename\n\n" + TRAILER.replace("H2", "H3"), author=("José Ñúñez", "j@x"))
# an AI review record and an attestation (both use the blob of a.txt at HEAD)
r = subprocess.run([AIS, "attest", "a.txt", "-a", "A2", "--ai-reviewed-by", "GPT-6 (OpenAI)", "--findings", "minor", "--to",
                    "reviews/r1.toml"], cwd=REPO, capture_output=True, text=True, env=ENV)
if r.returncode:
    print("SETUP attest failed:", r.stdout, r.stderr)
r2 = subprocess.run([AIS, "attest", "new.txt", "-H", "H3", "--reviewed-by", "Ünal"], cwd=REPO, capture_output=True,
                    text=True, env=ENV)
if r2.returncode:
    print("SETUP attest -H failed:", r2.stdout, r2.stderr)
commit("records\n\n" + TRAILER, author=("José Ñúñez", "j@x"))
# uncommitted edits: working tree blame
write("a.txt", (REPO / "a.txt").read_text().replace("line 10\n", "line ten\n"))
write("crlf.txt", b"one\r\nTWO\r\nthree\r\nfour\r\n")
write("filt.dat", "alpha\nbeta\ngamma\n")


def run_all(env):
    out = []
    for args in (["report", "--json"], ["lint"], ["diff", "HEAD~2", "--json"], ["report", "--files"]):
        r = subprocess.run([AIS, *args], cwd=REPO, capture_output=True, text=True, errors="backslashreplace", env=env)
        text = r.stdout
        if args[-1] == "--json":
            try:
                text = json.dumps(json.loads(r.stdout), indent=1, ensure_ascii=False, sort_keys=True)
            except ValueError:
                pass
        out.append(f"### {' '.join(args)} -> exit {r.returncode}\n{text}\n--stderr--\n{r.stderr}")
    return "\n".join(out)


baseline = run_all(ENV)
(BASE / "baseline.txt").write_text(baseline)

OTHER = BASE / "other"
OTHER.mkdir()
subprocess.run(["git", "init", "-q", "-b", "main", str(OTHER)], check=True, env=ENV)
subprocess.run(["git", "-C", str(OTHER), "commit", "-q", "--allow-empty", "-m", "x"], check=True,
               env={**ENV, "GIT_AUTHOR_NAME": "o", "GIT_AUTHOR_EMAIL": "o@x", "GIT_COMMITTER_NAME": "o",
                    "GIT_COMMITTER_EMAIL": "o@x"})
ATTR = BASE / "attributes"
ATTR.write_text("*.txt binary\n")
ATTR2 = BASE / "attributes-eol"
ATTR2.write_text("*.txt text eol=crlf\n")
MAILMAP = BASE / "mailmap"
MAILMAP.write_text("Mapped Person <m@x> Zoë Ärger <z@x>\nMapped Person <m@x> José Ñúñez <j@x>\n")
EXCL = BASE / "excludes"
EXCL.write_text("*.dat\n")
EXT = BASE / "extdiff.sh"
EXT.write_text("#!/bin/sh\necho 'external diff ran'\n")
EXT.chmod(0o755)

CONFIGS = {
    "i18n.logOutputEncoding=ISO-8859-1": "[i18n]\n\tlogOutputEncoding = ISO-8859-1\n",
    "diff.renameLimit=1": "[diff]\n\trenameLimit = 1\n",
    "diff.renames=false": "[diff]\n\trenames = false\n",
    "diff.algorithm=histogram": "[diff]\n\talgorithm = histogram\n",
    "diff.algorithm=patience": "[diff]\n\talgorithm = patience\n",
    "diff.context=10": "[diff]\n\tcontext = 10\n",
    "diff.orderFile": f"[diff]\n\torderFile = {BASE / 'order'}\n",
    "diff.suppressBlankEmpty": "[diff]\n\tsuppressBlankEmpty = true\n",
    "diff.colorMoved=zebra+color.ui=always": "[diff]\n\tcolorMoved = zebra\n[color]\n\tui = always\n",
    "color.diff=always": "[color]\n\tdiff = always\n",
    "color.blame/branch/status=always": "[color]\n\tblame = always\n\tbranch = always\n",
    "log.follow=true": "[log]\n\tfollow = true\n",
    "log.decorate/abbrevCommit/showRoot": "[log]\n\tdecorate = full\n\tabbrevCommit = true\n\tshowRoot = false\n",
    "log.mailmap+mailmap.file": f"[log]\n\tmailmap = true\n[mailmap]\n\tfile = {MAILMAP}\n",
    "format.pretty=fuller": "[format]\n\tpretty = fuller\n",
    "core.abbrev=4": "[core]\n\tabbrev = 4\n",
    "core.quotePath=false": "[core]\n\tquotePath = false\n",
    "core.autocrlf=true": "[core]\n\tautocrlf = true\n",
    "core.autocrlf=input": "[core]\n\tautocrlf = input\n",
    "core.eol=crlf+autocrlf=false": "[core]\n\teol = crlf\n",
    "core.attributesFile(*.txt binary)": f"[core]\n\tattributesFile = {ATTR}\n",
    "core.attributesFile(*.txt eol=crlf)": f"[core]\n\tattributesFile = {ATTR2}\n",
    "core.excludesFile(*.dat)": f"[core]\n\texcludesFile = {EXCL}\n",
    "filter.up.clean defined": "[filter \"up\"]\n\tclean = tr a-z A-Z\n\tsmudge = cat\n",
    "blame.ignoreRevsFile=missing": "[blame]\n\tignoreRevsFile = .git-blame-ignore-revs\n",
    "blame.markUnblamable/Ignored/coloring": "[blame]\n\tmarkUnblamableLines = true\n\tmarkIgnoredLines = true\n"
                                             "\tcoloring = highlightRecent\n\tblankBoundary = true\n\tshowEmail = true\n",
    "diff.ignoreSubmodules/relative": "[diff]\n\tignoreSubmodules = all\n\trelative = true\n",
    "core.whitespace/apply": "[core]\n\twhitespace = cr-at-eol,-trailing-space\n",
    "diff.noprefix/mnemonicPrefix": "[diff]\n\tnoprefix = true\n\tmnemonicPrefix = true\n",
    "diff.external": f"[diff]\n\texternal = {EXT}\n",
    "diff.dirstat/statGraphWidth": "[diff]\n\tdirstat = lines\n\tstatGraphWidth = 10\n",
    "notes.displayRef": "[notes]\n\tdisplayRef = refs/notes/*\n",
    "attr.tree=HEAD": "[attr]\n\ttree = HEAD\n",
    "core.commentChar=%": "[core]\n\tcommentChar = %\n",
    "pager/core.pager": "[core]\n\tpager = cat\n[pager]\n\tlog = true\n\tdiff = true\n",
    "include.path to a missing file": "[include]\n\tpath = /nonexistent/x\n",
    "safe.directory unrelated": "[safe]\n\tdirectory = /nowhere\n",
    "rebase/merge/pull irrelevant": "[pull]\n\trebase = true\n",
}
(BASE / "order").write_text("new.txt\nreviews/*\n*\n")

ENVS = {
    "GIT_EXTERNAL_DIFF": {"GIT_EXTERNAL_DIFF": str(EXT)},
    "GIT_CONFIG_COUNT(diff.algorithm=histogram)": {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "diff.algorithm",
                                                    "GIT_CONFIG_VALUE_0": "histogram"},
    "GIT_CONFIG_PARAMETERS(i18n.logOutputEncoding)": {"GIT_CONFIG_PARAMETERS": "'i18n.logoutputencoding=ISO-8859-1'"},
    "GIT_DIR=other repo": {"GIT_DIR": str(OTHER / ".git")},
    "GIT_WORK_TREE=other": {"GIT_WORK_TREE": str(OTHER)},
    "GIT_INDEX_FILE=/tmp/nonexistent-index": {"GIT_INDEX_FILE": str(BASE / "no-index")},
    "GIT_ATTR_SOURCE=HEAD~3": {"GIT_ATTR_SOURCE": "HEAD~3"},
    "GIT_NOTES_REF": {"GIT_NOTES_REF": "refs/notes/commits"},
    "GIT_FLUSH=1/GIT_TRACE=0": {"GIT_FLUSH": "1", "GIT_TRACE": "0"},
    "GIT_TRACE=1 (stderr)": {"GIT_TRACE": "1"},
    "GIT_PAGER/PAGER": {"GIT_PAGER": "cat", "PAGER": "less"},
    "LANG=C LC_ALL=C": {"LANG": "C", "LC_ALL": "C"},
    "LC_ALL unset, LANG unset": {"LANG": "", "LC_ALL": ""},
    "LANGUAGE=de LC_MESSAGES=de_DE": {"LANGUAGE": "de", "LC_MESSAGES": "de_DE.UTF-8"},
    "TZ=Pacific/Kiritimati": {"TZ": "Pacific/Kiritimati"},
    "PYTHONIOENCODING=latin-1": {"PYTHONIOENCODING": "latin-1"},
    "PYTHONHASHSEED=123": {"PYTHONHASHSEED": "123"},
    "GIT_NO_REPLACE_OBJECTS=0": {"GIT_NO_REPLACE_OBJECTS": "0"},
    "GIT_GRAFT_FILE (makes merge a root)": None,  # filled below
}

# a note on HEAD, so notes settings have something to show
g("notes", "add", "-m", "Human-Review: H0", "HEAD")
graft = BASE / "grafts"
graft.write_text(g("rev-parse", "HEAD~1").strip() + "\n")  # the rename commit without parents
ENVS["GIT_GRAFT_FILE (makes merge a root)"] = {"GIT_GRAFT_FILE": str(graft)}
baseline_after_notes = run_all(ENV)
if baseline_after_notes != baseline:
    print("NOTE: a git note on HEAD changes the output (notes are a local ref)")
    print("\n".join(list(difflib.unified_diff(baseline.splitlines(), baseline_after_notes.splitlines(), lineterm="", n=0))[:20]))
    baseline = baseline_after_notes


def compare(name, out):
    if out == baseline:
        print(f"SAME  {name}")
        return
    d = list(difflib.unified_diff(baseline.splitlines(), out.splitlines(), "baseline", name, lineterm="", n=0))
    print(f"DIFF  {name}")
    for line in d[2:30]:
        print("      " + line)
    if len(d) > 30:
        print(f"      ... {len(d) - 30} more diff lines")


for name, cfg in CONFIGS.items():
    home = BASE / ("home-" + str(abs(hash(name)) % 10 ** 8))
    home.mkdir()
    (home / ".gitconfig").write_text(cfg)
    compare("config " + name, run_all(clean_env(home)))

for name, extra in ENVS.items():
    compare("env " + name, run_all({**ENV, **extra}))

# replace refs (pinned in 0.23): sanity
g("replace", "--graft", g("rev-parse", "HEAD~1").strip())
compare("repo refs/replace graft (pinned)", run_all(ENV))
g("replace", "-d", g("rev-parse", "HEAD~1").strip())
# .git/info/grafts: repository-local like replace refs
(REPO / ".git" / "info").mkdir(exist_ok=True)
shutil.copy(graft, REPO / ".git" / "info" / "grafts")
compare("repo .git/info/grafts", run_all(ENV))
(REPO / ".git" / "info" / "grafts").unlink()
# repository-local .mailmap committed? (an input, but check whether it is read)
write(".mailmap", MAILMAP.read_text())
compare("untracked .mailmap in working tree (input: a new file)", run_all(ENV))
(REPO / ".mailmap").unlink()
# repository-local config of the clone (.git/config), not committed: also "the user's git configuration"
g("config", "i18n.logOutputEncoding", "ISO-8859-1")
compare("repo .git/config i18n.logOutputEncoding", run_all(ENV))
g("config", "--unset", "i18n.logOutputEncoding")
compare("final re-run of baseline", run_all(ENV))
print("""
LEGEND (reviewer's reading of the DIFF lines):
  findings      : i18n.logOutputEncoding (config, GIT_CONFIG_PARAMETERS, .git/config), diff.renameLimit,
                  filter.<x>.clean defined, blame.ignoreRevsFile naming a missing file, GIT_GRAFT_FILE, .git/info/grafts
  not findings  : GIT_DIR / GIT_WORK_TREE / GIT_INDEX_FILE / GIT_ATTR_SOURCE (the caller points git at other
                  data; GIT_ATTR_SOURCE=HEAD~3 makes git fail, exit 2), PYTHONIOENCODING (output encoding only),
                  untracked .mailmap (a new working-tree file is an input)""")
