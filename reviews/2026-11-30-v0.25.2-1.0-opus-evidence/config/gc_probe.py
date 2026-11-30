#!/usr/bin/env python3
"""Probe: gc (contract 4.2.5: deletes only entries that cover no line, leaves the file as it is when it
can't tell the entries apart; commands.md gc). Usage: python3 gc_probe.py /path/to/aisignoff"""
import os, shutil, subprocess, sys, tomllib
from pathlib import Path

A = sys.argv[1]
BASE = Path(__file__).resolve().parent / "gc"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@b",
           GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@b")
HEAD = ('version = 4\n\n[history]\ndefault-branch = "main"\n\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\n'
        'Human-Review = "H2"\nAI-Review = "A0"\nReviewed-by = "J"\n')


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], env=ENV, capture_output=True, text=True, check=True).stdout.strip()


def blob(text):
    return subprocess.run(["git", "hash-object", "--stdin"], input=text, capture_output=True, text=True, check=True).stdout.strip()


DEAD = blob("one\n")    # a.py's first content, replaced later: covers no line
ALIVE = blob("bee\n")   # b.py's content: covers its line


def scenario(name, template, records=None, crlf=False, top=""):
    """template: SIGNOFF.toml text after HEAD, with {dead}, {alive}, {c1} filled in after commit 1."""
    d = BASE / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    git(d, "init", "-q", "-b", "main")
    (d / "a.py").write_text("one\n")
    (d / "b.py").write_text("bee\n")
    (d / "SIGNOFF.toml").write_text(HEAD)
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "c1")
    c1 = git(d, "rev-parse", "HEAD")
    (d / "a.py").write_text("two\n")
    text = HEAD.replace("version = 4\n", "version = 4\n" + top.format(dead=DEAD, alive=ALIVE, c1=c1), 1) + template.format(dead=DEAD, alive=ALIVE, c1=c1)
    (d / "SIGNOFF.toml").write_bytes(text.replace("\n", "\r\n").encode() if crlf else text.encode())
    for rel, t in (records or {}).items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(t.format(dead=DEAD, alive=ALIVE, c1=c1))
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "c2")
    return d


def gc(d, *extra):
    r = subprocess.run([A, "--root", str(d), "gc", *extra], env=ENV, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip().replace("\n", " | ")


def entries(d):
    data = tomllib.loads((d / "SIGNOFF.toml").read_text(encoding="utf-8"))
    return [(a.get("path"), (a.get("blob") or "")[:7] or None, a.get("Human-Review"), a.get("Reviewed-by"))
            for a in data.get("attestations", [])], [(c["commit"][:7], c.get("Human-Review")) for c in data.get("commits", [])], data


def check(label, d, expect_code, expect_att=None, expect_unchanged=False, extra=()):
    before = (d / "SIGNOFF.toml").read_bytes()
    code, out = gc(d, *extra)
    after = (d / "SIGNOFF.toml").read_bytes()
    try:
        att, com, data = entries(d)
        keep = {k: data[k] for k in data if k not in ("attestations", "commits")}
        before_keep = {k: v for k, v in tomllib.loads(before.decode()).items() if k not in ("attestations", "commits")}
        others_ok = keep == before_keep
    except Exception as e:
        att, com, others_ok = f"INVALID TOML: {e}", None, False
    ok = code == expect_code and others_ok
    if expect_unchanged:
        ok = ok and after == before
    if expect_att is not None:
        ok = ok and att == expect_att
    print(f"[{'OK ' if ok else 'BAD'}] {label}: expected exit {expect_code}, attestations {expect_att}"
          f"{', file byte-identical' if expect_unchanged else ''}, other tables untouched; observed exit {code}, "
          f"attestations {att}, other tables untouched={others_ok}, byte-identical={after == before}: {out[:230]}")
    return d


T_DEAD = '\n[[attestations]]\npath = "a.py"\nblob = "{dead}"\nHuman-Review = "H3"\nReviewed-by = "J"\n'
T_ALIVE = '\n[[attestations]]\npath = "b.py"\nblob = "{alive}"\nHuman-Review = "H3"\nReviewed-by = "J"\n'
ALIVE_ROW = [("b.py", ALIVE[:7], "H3", "J")]

check("plain: one dead, one alive", scenario("plain", T_DEAD + T_ALIVE), 0, ALIVE_ROW)
check("dry-run", scenario("dryrun", T_DEAD + T_ALIVE), 0, None, True, extra=("--dry-run",))
check("duplicate dead entries", scenario("dup", T_DEAD + T_DEAD + T_ALIVE), 0, ALIVE_ROW)
check("same path+blob, different reviewer, both dead", scenario("dup2", T_DEAD + T_DEAD.replace('"J"', '"K"') + T_ALIVE), 0, ALIVE_ROW)
check("comments inside and between entries", scenario("comments",
      "\n# about the dead one\n[[attestations]]  # trailing\npath = \"a.py\" # c\nblob = \"{dead}\"\n# inner\nHuman-Review = \"H3\"\nReviewed-by = \"J\"\n# about the alive one\n" + T_ALIVE), 0, ALIVE_ROW)
check("inline array of attestations (can't tell apart)", scenario("inline", "", top=
      'attestations = [{{path = "a.py", blob = "{dead}", Human-Review = "H3", Reviewed-by = "J"}}, '
      '{{path = "b.py", blob = "{alive}", Human-Review = "H3", Reviewed-by = "J"}}]\n'), 2, None, True)
check("inline table per entry inside [[attestations]]? (names as multi-line array)", scenario("multiline",
      '\n[[attestations]]\npath = "a.py"\nblob = "{dead}"\nHuman-Review = "H3"\nReviewed-by = [\n  "J",\n  "K",\n]\n' + T_ALIVE), 0, ALIVE_ROW)
check("CRLF SIGNOFF.toml", scenario("crlf", T_DEAD + T_ALIVE, crlf=True), 0, ALIVE_ROW)
check("quoted and spaced headers", scenario("quoted",
      T_DEAD.replace("[[attestations]]", '[[ "attestations" ]]') + T_ALIVE.replace("[[attestations]]", "[['attestations']]")), 0, ALIVE_ROW)
check("entries split around another table ([policy] in between)", scenario("split",
      T_DEAD + '\n[policy]\n"*" = {{ human = "H1" }}\n' + T_ALIVE), 0, ALIVE_ROW)
check("header-like line inside a multi-line string of a dead entry", scenario("mlstring",
      '\n[[attestations]]\npath = "a.py"\nblob = "{dead}"\nHuman-Review = "H3"\nReviewed-by = """J\n[policy]\n"""\n' + T_ALIVE), 2, None, True)
check("header-like line inside a multi-line string of an alive entry", scenario("mlstring2",
      T_DEAD + '\n[[attestations]]\npath = "b.py"\nblob = "{alive}"\nHuman-Review = "H3"\nReviewed-by = """J\n[[attestations]]\n"""\n'), 2, None, True)
check("dead entry followed by a comment-looking line in a multi-line string", scenario("mlhash",
      '\n[[attestations]]\npath = "a.py"\nblob = "{dead}"\nHuman-Review = "H3"\nReviewed-by = """J\n# x"""\n' + T_ALIVE), 0, ALIVE_ROW)
# commit attestations: same commit, different paths
check("same commit, a.py dead, b.py alive", scenario("samecommit",
      '\n[[attestations]]\ncommit = "{c1}"\npath = "a.py"\nHuman-Review = "H3"\nReviewed-by = "J"\n'
      '\n[[attestations]]\ncommit = "{c1}"\npath = "b.py"\nHuman-Review = "H3"\nReviewed-by = "J"\n'), 0, [("b.py", None, "H3", "J")])
# record files
REC = '[[attestations]]\npath = "{p}"\nblob = "{b}"\nAI-Review = "A1"\nAI-Reviewed-by = "GPT Sol (OpenAI)"\nAI-Review-Findings = "none"\n'
d = scenario("records", "", {"reviews/dead.toml": REC.format(p="a.py", b="{dead}"),
                             "reviews/alive.toml": REC.format(p="b.py", b="{alive}"),
                             "reviews/mixed.toml": REC.format(p="a.py", b="{dead}") + "\n" + REC.format(p="b.py", b="{alive}"),
                             "reviews/sub/dead.toml": REC.format(p="a.py", b="{dead}")})
code, out = gc(d)
left = sorted(str(p.relative_to(d)) for p in (d / "reviews").rglob("*.toml"))
exp = ["reviews/alive.toml", "reviews/mixed.toml", "reviews/sub/dead.toml"]
print(f"[{'OK ' if code == 0 and left == exp else 'BAD'}] record files: expected exit 0, left {exp}; observed exit {code}, left {left}: {out[:200]}")
# a dead [[commits]] entry: c1 owns no line any more once both files changed
d = scenario("commits", '\n[[commits]]\ncommit = "{c1}"\nHuman-Review = "H3"\nReviewed-by = "J"\n')
(d / "b.py").write_text("bee2\n")
git(d, "commit", "-qam", "c3")
before = (d / "SIGNOFF.toml").read_text()
code, out = gc(d)
after = tomllib.loads((d / "SIGNOFF.toml").read_text())
print(f"[{'OK ' if code == 0 and 'commits' not in after else 'BAD'}] dead [[commits]] entry: expected exit 0, entry deleted; observed exit {code}, commits={after.get('commits')}: {out[:200]}")
# an entry of an excluded file stays
d = scenario("excluded", T_DEAD + T_ALIVE)
text = (d / "SIGNOFF.toml").read_text().replace("version = 4\n", 'version = 4\nexclude = ["a.py"]\n', 1)
(d / "SIGNOFF.toml").write_text(text)
git(d, "commit", "-qam", "exclude")
check("entry of an excluded file stays", d, 0, None)
