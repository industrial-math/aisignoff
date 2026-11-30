"""Pre-merge view (report --declare-from on the PR branch, and in a merge preview) vs post-merge view
(report on main after landing) for the same content, per line. Contract §5.7, history.md "Lines that haven't landed yet".
Usage: python probe_premerge.py /path/to/aisignoff"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import Repo, show, DECL, lines_of  # noqa: E402

TOOL = str(Path(sys.argv[1]).resolve())
DESC = DECL["G2H1A1"]


def compare(name, setup, files, methods=("merge", "squash"), preview=True, branch=True):
    """branch=False: main moved on, so the branch has other content than the merge; only the preview is compared."""
    for method in methods:
        r = Repo(TOOL, history=f'merge-method = "{method}"')
        try:
            setup(r)  # leaves the PR on branch 'feat', main possibly moved on
            desc = Path(r.dir.name) / "desc.md"
            desc.write_text(DESC + "\n")
            r.git("switch", "-q", "feat")
            pre = r.report("--declare-from", str(desc))
            dj = json.loads(r.aisignoff("diff", "main", "--declare-from", str(desc), "--json", "--files").stdout)
            prev = None
            if preview and method == "merge":
                r.git("switch", "-q", "--detach", "main")
                r.git("merge", "-q", "--no-ff", "feat", "-m", "preview")
                prev = r.report("--declare-from", str(desc))
            r.git("switch", "-q", "main")
            if method == "merge":
                r.merge("feat", DESC)
            else:
                r.squash("feat", DESC)
            post = r.report()
            for f in files:
                a, b = lines_of(pre, f, True), lines_of(post, f, True)
                if branch:
                    show(f"{name} [{method}] {f}: pre-merge(branch) vs post-merge", b, a)
                if prev is not None:
                    show(f"{name} [{method}] {f}: pre-merge(preview) vs post-merge", b, lines_of(prev, f, True))
            # diff --json added-line levels vs the post-merge levels of the lines the change landed
            landed = r.git("rev-parse", "HEAD")
            post_counts = {}
            for f in post["files"]:
                for p in f.get("parts") or []:
                    if p["kinds"]["AI-Generation"] in ("commit",) and "Squash" in p["source"] or landed[:7] in p["source"]:
                        post_counts[p["AI-Generation"]] = post_counts.get(p["AI-Generation"], 0) + p["lines"]
            gen_added = dj["total"]["levels_added"].get("AI-Generation", {})
            print(f"info {name} [{method}]: diff --json levels_added.AI-Generation={gen_added}, "
                  f"post-merge lines owned by landing commit by generation={post_counts}")
        except Exception as e:
            print(f"FAIL {name} [{method}]: {type(e).__name__}: {str(e)[:300]}")
        finally:
            r.close()


def simple(r):
    r.write("f.txt", "a\nb\nc\nd\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nB\nc\nd\n"); r.commit("agent", "G3")
    r.write("f.txt", "a\nB\nC\nd\ne\n"); r.commit("hand", "G0H2")
    r.git("switch", "-q", "main")


def main_moved(r):
    r.write("f.txt", "".join(f"l{i}\n" for i in range(20))); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "".join(f"l{i}\n" if i != 15 else "PR\n" for i in range(20))); r.commit("agent", "G3")
    r.git("switch", "-q", "main")
    r.write("f.txt", "".join(f"l{i}\n" if i != 2 else "MAIN\n" for i in range(20))); r.commit("main edit", "G1H1A2")


def slider(r):
    base = "def a():\n    pass\n\ndef c():\n    pass\n"
    r.write("f.py", base); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.py", "def a():\n    pass\n\ndef b():\n    pass\n\ndef c():\n    pass\n"); r.commit("agent", "G3")
    r.git("switch", "-q", "main")


def slider2(r):
    # a classic indent-heuristic slider: an inserted block inside nested code
    base = ("def f():\n    if x:\n        y()\n\n    if z:\n        w()\n\n    return 1\n")
    new = ("def f():\n    if x:\n        y()\n\n    if q:\n        r()\n\n    if z:\n        w()\n\n    return 1\n")
    r.write("f.py", base); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.py", new); r.commit("agent", "G3")
    r.git("switch", "-q", "main")


def whitespace_only(r):
    r.write("f.py", "if x:\n    y = 1\n    z = 2\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.py", "if x:\n        y = 1\n    z = 3\n"); r.commit("reindent+edit", "G3")
    r.git("switch", "-q", "main")


def update_branch(r):
    r.write("f.txt", "".join(f"l{i}\n" for i in range(20))); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "".join(f"l{i}\n" if i != 15 else "PR\n" for i in range(20))); r.commit("agent", "G3")
    r.git("switch", "-q", "main")
    r.write("f.txt", "".join(f"l{i}\n" if i != 2 else "MAIN\n" for i in range(20))); r.commit("main edit", "G1H1A2")
    r.git("switch", "-q", "feat"); r.git("merge", "-q", "--no-ff", "main", "-m", "Merge main into feat")
    lines = (r.root / "f.txt").read_text().splitlines(True); lines[5] = "PR2\n"
    r.write("f.txt", "".join(lines)); r.commit("hand", "G0H2")
    r.git("switch", "-q", "main")


def binary_to_text(r):
    r.write("f", b"\0head\nkeep1\nkeep2\n"); r.commit("binary", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f", b"new\nkeep1\nkeep2\n"); r.commit("agent", "G3")
    r.git("switch", "-q", "main")


def rename_edit(r):
    r.write("a.txt", "".join(f"line {i}\n" for i in range(10))); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.git("mv", "a.txt", "b.txt")
    r.write("b.txt", "".join(f"line {i}\n" for i in range(10)).replace("line 5", "LINE 5")); r.commit("move", "G3")
    r.git("switch", "-q", "main")


def rename_heavy_edit(r):
    # ~50% similarity: where diff -M and blame's rename following may disagree
    r.write("a.txt", "".join(f"original line number {i}\n" for i in range(10))); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.git("mv", "a.txt", "b.txt")
    r.write("b.txt", "".join(f"original line number {i}\n" if i < 5 else f"new {i}\n" for i in range(10))); r.commit("move", "G3")
    r.git("switch", "-q", "main")


def moved_block(r):
    r.write("f.txt", "".join(f"l{i}\n" for i in range(10))); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    lines = [f"l{i}\n" for i in range(10)]
    lines = lines[5:8] + lines[:5] + lines[8:]
    r.write("f.txt", "".join(lines)); r.commit("move block", "G3")
    r.git("switch", "-q", "main")


def stacked(r):
    r.write("f.txt", "a\nb\nc\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nB\nc\n"); r.commit("A1", "G1")
    r.git("switch", "-qc", "child")
    r.write("f.txt", "a\nB\nC\n"); r.commit("B agent", "G3")
    r.git("switch", "-q", "feat"); r.git("merge", "-q", "--no-ff", "child", "-m", "Merge child", "-m", DECL["G3H1A0"])
    r.git("switch", "-q", "main")


def attest_in_pr(r):
    r.write("f.txt", "a\nb\nc\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nB\nc\n"); r.commit("agent", "G3")
    blob = r.git("rev-parse", "HEAD:f.txt")
    r.write("SIGNOFF.toml", (r.root / "SIGNOFF.toml").read_text() +
            f'\n[[attestations]]\npath = "f.txt"\nblob = "{blob}"\nHuman-Review = "H3"\nReviewed-by = "Jane Doe"\n')
    r.commit("attest", "none")
    r.git("switch", "-q", "main")


def new_file_and_empty(r):
    r.write("f.txt", "a\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("new.txt", "x\ny\n"); r.write("empty", ""); r.write("bin", b"\0\x01\x02")
    (r.root / "link").symlink_to("target\nline2")
    r.commit("agent", "G3")
    r.git("switch", "-q", "main")


def crlf_whitespace(r):
    r.write("f.txt", "a\r\nb\r\nc\r\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nb\r\nC\r\n"); r.commit("eol", "G3")
    r.git("switch", "-q", "main")


def trailing_newline(r):
    r.write("f.txt", "a\nb"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nb\nc\n"); r.commit("agent", "G3")
    r.git("switch", "-q", "main")


compare("simple", simple, ["f.txt"])
compare("main moved on", main_moved, ["f.txt"], branch=False)
compare("slider (blank-line placement)", slider, ["f.py"])
compare("slider2 (indent heuristic)", slider2, ["f.py"])
compare("whitespace-only change", whitespace_only, ["f.py"])
compare("branch merged main, then edited", update_branch, ["f.txt"])
compare("binary -> text (D6)", binary_to_text, ["f"])
compare("rename with edit", rename_edit, ["b.txt"])
compare("rename at ~50% similarity", rename_heavy_edit, ["b.txt"])
compare("moved block", moved_block, ["f.txt"])
compare("stacked PR (child merged into feat)", stacked, ["f.txt"])
compare("attestation added in the PR", attest_in_pr, ["f.txt"])
compare("new text/empty/binary/symlink", new_file_and_empty, ["new.txt", "empty", "bin", "link"])
compare("CRLF->LF whitespace", crlf_whitespace, ["f.txt"])
compare("missing final newline", trailing_newline, ["f.txt"])
