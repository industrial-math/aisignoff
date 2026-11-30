#!/usr/bin/env python3
"""Probe: the check before the merge and the add-only review folder (contract 4.4.2, 4.4.3;
history.md "The review folder"; ci.md). Each case builds main, then a pull request branch, and runs
lint --declare-from desc.md --base main. Usage: python3 pr_probe.py /path/to/aisignoff"""
import os, shutil, subprocess, sys
from pathlib import Path

A = sys.argv[1]
BASE = Path(__file__).resolve().parent / "pr"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@b",
           GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@b")
DESC = "Change\n\nAI-Generation: G0\nHuman-Review: H2\nReviewed-by: Jane\nAI-Review: A0\n"


def signoff(review=None, history=True):
    s = 'version = 4\n'
    if history:
        s += '\n[history]\ndefault-branch = "main"\n'
    if review is not None:
        s += f'\n[review]\ndir = "{review}"\n'
    return s + ('\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H2"\nAI-Review = "A0"\n'
                'Reviewed-by = "J"\n')


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], env=ENV, capture_output=True, text=True, check=True).stdout.strip()


def blob(text):
    return subprocess.run(["git", "hash-object", "--stdin"], input=text, capture_output=True, text=True, check=True).stdout.strip()


def rec(path, content):
    return (f'[[attestations]]\npath = "{path}"\nblob = "{blob(content)}"\nAI-Review = "A1"\n'
            'AI-Reviewed-by = "GPT Sol (OpenAI)"\nAI-Review-Findings = "none"\n')


def setup(name, folder="reviews", review=None, history=True):
    """main: a.py ("one"), b.py ("bee"); FOLDER/live.toml covers b.py, FOLDER/dead.toml covers an old
    a.py ("zero"), FOLDER/report.md, FOLDER/sub/evidence.txt. Returns the repo on branch 'pr'."""
    d = BASE / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    git(d, "init", "-q", "-b", "main")
    (d / "SIGNOFF.toml").write_text(signoff(review, history))
    (d / "a.py").write_text("zero\n")
    (d / "b.py").write_text("bee\n")
    (d / "notes").mkdir()
    (d / "notes/r.toml").write_text("# notes\n")
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "c1")
    (d / "a.py").write_text("one\n")
    f = d / folder
    (f / "sub").mkdir(parents=True)
    (f / "live.toml").write_text(rec("b.py", "bee\n"))
    (f / "dead.toml").write_text(rec("a.py", "zero\n"))
    (f / "report.md").write_text("report\n")
    (f / "sub/evidence.txt").write_text("e\n")
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "c2")
    git(d, "checkout", "-q", "-b", "pr")
    (BASE / "desc.md").write_text(DESC)
    return d


def lint(d):
    r = subprocess.run([A, "--root", str(d), "lint", "--declare-from", str(BASE / "desc.md"), "--base", "main"],
                       env=ENV, capture_output=True, text=True)
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
    msg = next((l for l in lines if "review folder" in l or "✗" in l or "aisignoff lint:" in l), lines[-1] if lines else "")
    return r.returncode, msg.strip()


def case(label, d, expect, commit=True):
    if commit:
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "pr change", "--allow-empty")
    code, msg = lint(d)
    print(f"[{'OK ' if code == expect else 'BAD'}] {label}: expected exit {expect}; observed exit {code}: {msg[:230]}")


BASE.mkdir(parents=True, exist_ok=True)
d = setup("baseline"); case("baseline: no change", d, 0)
d = setup("modify-live"); (d / "reviews/live.toml").write_text(rec("b.py", "bee\n") + "# edited\n"); case("modify a record file", d, 1)
d = setup("modify-dead"); (d / "reviews/dead.toml").write_text(rec("a.py", "zero\n") + "# edited\n"); case("modify a record file that covers no line", d, 1)
d = setup("delete-live"); (d / "reviews/live.toml").unlink(); case("delete a record file that covers lines", d, 1)
d = setup("delete-dead"); (d / "reviews/dead.toml").unlink(); case("delete a record file that covers no line", d, 0)
d = setup("delete-report"); (d / "reviews/report.md").unlink(); case("delete a report (not a record)", d, 1)
d = setup("rename-live"); git(d, "mv", "reviews/live.toml", "reviews/live2.toml"); case("rename a record file that covers lines", d, 1)
d = setup("rename-report"); git(d, "mv", "reviews/report.md", "reviews/report2.md"); case("rename a report", d, 1)
d = setup("rename-dead-out"); git(d, "mv", "reviews/dead.toml", "dead.toml"); case("move a dead record file out of the folder (it becomes a file to declare)", d, 0)
d = setup("modify-evidence"); (d / "reviews/sub/evidence.txt").write_text("changed\n"); case("modify evidence in a subfolder", d, 1)
d = setup("delete-sub-toml"); (d / "reviews/sub/x.toml").write_text(rec("a.py", "zero\n")); git(d, "add", "-A"); git(d, "commit", "-qm", "x"); git(d, "checkout", "-q", "main"); git(d, "merge", "-q", "--ff-only", "pr"); git(d, "checkout", "-q", "pr"); (d / "reviews/sub/x.toml").unlink(); case("delete a dead-looking .toml in a subfolder (evidence, add-only)", d, 1)
d = setup("add-sub-toml"); (d / "reviews/sub/new.toml").write_text(rec("b.py", "bee\n")); case("add a .toml in a subfolder only", d, 0)
d = setup("add-record-only"); (d / "reviews/new.toml").write_text(rec("b.py", "bee\n")); case("add a record file only", d, 0)
d = setup("add-record-and-content"); (d / "reviews/new.toml").write_text(rec("b.py", "bee\n")); (d / "b.py").write_text("bee\nmore\n"); case("add a record file and change content outside", d, 1)
d = setup("add-sub-record-and-content"); (d / "reviews/sub/new.toml").write_text(rec("b.py", "bee\n")); (d / "b.py").write_text("bee\nmore\n"); case("add a subfolder .toml and change content outside (not a record: allowed)", d, 0)
d = setup("add-report-and-content"); (d / "reviews/r2.md").write_text("r\n"); (d / "b.py").write_text("bee\nmore\n"); case("add a report and change content outside", d, 0)
d = setup("uncommitted-modify"); (d / "reviews/live.toml").write_text(rec("b.py", "bee\n") + "# edited\n"); case("modify a record file, not committed", d, 1, commit=False)
d = setup("typechange"); (d / "notes/r.toml").write_text(rec("b.py", "bee\n")); git(d, "add", "-A"); git(d, "commit", "-qm", "n"); git(d, "checkout", "-q", "main"); git(d, "merge", "-q", "--ff-only", "pr"); git(d, "checkout", "-q", "pr"); (d / "reviews/live.toml").unlink(); os.symlink("../notes/r.toml", d / "reviews/live.toml"); case("replace a record file with a symlink", d, 1)
# other review folders
d = setup("dir-audit", folder="audit", review="audit"); (d / "audit/live.toml").write_text("# edited\n" + rec("b.py", "bee\n")); case("[review] dir = audit: modify audit/live.toml", d, 1)
d = setup("dir-nested", folder="docs/audit", review="docs/audit"); (d / "docs/audit/live.toml").write_text("# edited\n" + rec("b.py", "bee\n")); case("[review] dir = docs/audit: modify a record", d, 1)
d = setup("dir-slash", folder="reviews", review="reviews/"); (d / "reviews/live.toml").write_text("# edited\n" + rec("b.py", "bee\n")); case("[review] dir = 'reviews/': modify a record", d, 1)
d = setup("dir-dot", folder="reviews", review="./reviews"); (d / "reviews/live.toml").write_text("# edited\n" + rec("b.py", "bee\n")); case("[review] dir = './reviews': modify a record", d, 1)
d = setup("dir-change", folder="reviews"); (d / "SIGNOFF.toml").write_text(signoff("audit")); case("the PR changes [review] dir", d, 1)
d = setup("dir-change-and-modify", folder="reviews"); (d / "SIGNOFF.toml").write_text(signoff("audit")); (d / "reviews/live.toml").write_text("# edited\n" + rec("b.py", "bee\n")); case("the PR changes [review] dir and modifies an old record (--allow-policy-change not given)", d, 1)
d = setup("no-history"); (d / "SIGNOFF.toml").write_text(signoff(history=False)); git(d, "commit", "-qam", "x"); git(d, "checkout", "-q", "main"); git(d, "merge", "-q", "--ff-only", "pr"); git(d, "checkout", "-q", "pr"); (d / "reviews/live.toml").write_text("# edited\n" + rec("b.py", "bee\n")); case("without [history]: modify a file in reviews/", d, 1)

# symlinks: a record file that is a symlink to a file outside the folder
d = setup("symlink-record")
os.symlink("../notes/r.toml", d / "reviews/link.toml")
(d / "notes/r.toml").write_text(rec("b.py", "bee\n"))
git(d, "add", "-A"); git(d, "commit", "-qm", "notes")
case("PR adds reviews/link.toml -> ../notes/r.toml and the target's content", d, 1, commit=False)
d = setup("symlink-record-2step")
(d / "notes/r.toml").write_text('[[attestations]]\npath = "b.py"\nblob = "' + blob("bee\n") + '"\nAI-Review = "A1"\nAI-Reviewed-by = "GPT Sol (OpenAI)"\nAI-Review-Findings = "none"\n')
git(d, "add", "-A"); git(d, "commit", "-qm", "notes"); git(d, "checkout", "-q", "main"); git(d, "merge", "-q", "--ff-only", "pr")
git(d, "checkout", "-q", "-b", "pr2")
os.symlink("../notes/r.toml", d / "reviews/link.toml")
case("step 2: a PR that only adds the symlink reviews/link.toml (review-only)", d, 0)
git(d, "checkout", "-q", "main"); git(d, "merge", "-q", "--ff-only", "pr2"); git(d, "checkout", "-q", "-b", "pr3")
(d / "notes/r.toml").write_text((d / "notes/r.toml").read_text().replace('"A1"', '"A3"').replace('"GPT Sol (OpenAI)"', '"GPT Sol (OpenAI), https://example.org/r"').replace('"none"', '"critical"'))
git(d, "commit", "-qam", "edit notes")
code, msg = lint(d)
r = subprocess.run([A, "--root", str(d), "report", "--files", "--json"], env=ENV, capture_output=True, text=True)
import json
b = next((f for f in json.loads(r.stdout)["files"] if f["path"] == "b.py"), {}) if r.returncode == 0 else {}
print(f"[{'OK ' if code == 1 else 'BAD'}] step 3: a PR that edits notes/r.toml (outside the folder) rewrites the record behind reviews/link.toml: "
      f"expected exit 1 (the folder's records are add-only); observed exit {code}: {msg[:120]}; b.py now reads AI-Review={b.get('AI-Review')} Findings={b.get('Findings')}")
