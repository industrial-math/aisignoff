"""Line resolution of aisignoff vs docs/history.md, levels.md (Findings), contract §5.
Usage: python probe_resolve.py /path/to/aisignoff
Each case prints OK/DIFF, expected (per docs) and observed per line as 'G H A F'."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import Repo, show, DECL  # noqa: E402

TOOL = str(Path(sys.argv[1]).resolve())
FL = "G0 H0 A0 F-"  # the file-level declaration of every probe


def case(fn):
    r = None
    try:
        fn()
    except Exception as e:  # report and go on
        print(f"FAIL {fn.__name__}: {type(e).__name__}: {str(e)[:400]}")
    return fn


@case
def basic_owner():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\nc\n"); r.commit("add", "G0H1")
    r.write("f.txt", "a\nB\nc\n"); r.commit("edit", "G2H1A1")
    show("basic owner per line", ["G0 H1 A0 F-", "G2 H1 A1 F1", "G0 H1 A0 F-"], r.lines("f.txt"))
    r.close()


@case
def whitespace():
    for ignore, exp in (("", "G0 H1 A0 F-"), ("ignore-whitespace = false", "G3 H1 A0 F-")):
        r = Repo(TOOL, history=ignore)
        r.write("f.py", "if x:\n    y = 1\n"); r.commit("add", "G0H1")
        r.write("f.py", "if x:\n        y = 1\n"); r.commit("reindent", "G3H1A0")
        show(f"reindent, {ignore or 'ignore-whitespace default'}", ["G0 H1 A0 F-", exp], r.lines("f.py"))
        r.close()


@case
def ignore_revs():
    r = Repo(TOOL)
    r.write("f.py", "x=1\ny=2\n"); r.commit("add", "G0H1")
    r.write("f.py", "x = 1\ny = 2\n"); fmt = r.commit("format", "none")
    r.write(".git-blame-ignore-revs", fmt + "\n"); r.commit("ignore it", "G0H2")
    show("ignore-revs gives reformatted lines back", ["G0 H1 A0 F-", "G0 H1 A0 F-"], r.lines("f.py"))
    # and with -w off, the ignore-revs still applies
    r.close()


@case
def merge_generation():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\nc\nd\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nB\nc\nd\n"); r.commit("agent", "G3")         # raises to G3
    r.write("f.txt", "a\nB\nC\nd\n"); r.commit("by hand", "G0H2")     # can't lower
    r.write("f.txt", "a\nB\nC\nD\n"); r.commit("nothing", "none")
    r.git("switch", "-q", "main")
    r.merge("feat", "G2H1A1")
    show("merge: raise G3, can't lower, undeclared branch commit",
         ["G0 H1 A0 F-", "G3 H1 A1 F1", "G2 H1 A1 F1", "G2 H1 A1 F1"], r.lines("f.txt"))
    r.close()


@case
def merge_lowered_by_commits_entry():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nB\n"); low = r.commit("by hand", "G0H2")
    r.write("f.txt", "A\nB\n"); r.commit("agent", "G3")
    r.git("switch", "-q", "main")
    r.merge("feat", "G2H1A1")
    sig = (r.root / "SIGNOFF.toml").read_text()
    r.write("SIGNOFF.toml", sig + f'\n[[commits]]\ncommit = "{low}"\nAI-Generation = "G0"\n')
    r.commit("correct", "G0H1")
    show("[[commits]] lowers a branch commit's generation inside a merge",
         ["G3 H1 A1 F1", "G0 H1 A1 F1"], r.lines("f.txt"))
    r.close()


@case
def attest_blob():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\nc\n"); r.commit("add", "G0H1")
    blob = r.git("rev-parse", "HEAD:f.txt")
    sig = (r.root / "SIGNOFF.toml").read_text()
    r.write("SIGNOFF.toml", sig + f'\n[[attestations]]\npath = "f.txt"\nblob = "{blob}"\nHuman-Review = "H2"\nReviewed-by = "Jane Doe"\n')
    r.commit("attest", "G0H1")
    r.write("f.txt", "a\nB\nc\n"); r.commit("edit", "G0H1")
    show("blob attestation covers the lines the content had",
         ["G0 H2 A0 F- [Jane Doe|]", "G0 H1 A0 F- [Rev One|]", "G0 H2 A0 F- [Jane Doe|]"], r.lines("f.txt", names=True))
    r.close()


@case
def attest_tie_and_todo():
    r = Repo(TOOL)
    r.write("f.txt", "a\n"); r.commit("add", "G0H2")
    r.write("g.txt", "a\n"); r.commit("add g", "AI-Generation: G0\nHuman-Review:\nAI-Review: A0")
    sig = (r.root / "SIGNOFF.toml").read_text()
    b1, b2 = r.git("rev-parse", "HEAD:f.txt"), r.git("rev-parse", "HEAD:g.txt")
    r.write("SIGNOFF.toml", sig + f'\n[[attestations]]\npath = "f.txt"\nblob = "{b1}"\nHuman-Review = "H2"\nReviewed-by = "Jane Doe"\n'
            f'\n[[attestations]]\npath = "g.txt"\nblob = "{b2}"\nHuman-Review = "H1"\nReviewed-by = "Jane Doe"\n')
    r.commit("attest", "G0H1")
    show("tie: attestation's names", ["G0 H2 A0 F- [Jane Doe|]"], r.lines("f.txt", names=True))
    show("TODO owner below attestation H1", ["G0 H1 A0 F- [Jane Doe|]"], r.lines("g.txt", names=True))
    r.close()


@case
def partial_and_undeclared():
    r = Repo(TOOL)
    r.write("f.txt", "a\n"); r.commit("partial", "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Rev One")
    r.write("g.txt", "a\n"); r.commit("undeclared", "none")
    obs = r.lines("f.txt")
    show("partial declaration (no AI-Review) is an error", ["G0 H1 None F- ERR"], obs)
    show("undeclared owner -> file level", [FL], r.lines("g.txt"))
    r.close()
    r = Repo(TOOL, history='undeclared = "error"')
    r.write("g.txt", "a\n"); r.commit("undeclared", "none")
    show('undeclared = "error" -> error', ["None None None F- ERR"], r.lines("g.txt"))
    r.close()
    r = Repo(TOOL)
    r.write("g.txt", "a\n"); first = r.commit("old undeclared", "none")
    r.write("h.txt", "a\n"); r.commit("new undeclared", "none")
    sig = (r.root / "SIGNOFF.toml").read_text()
    r.write("SIGNOFF.toml", sig.replace("enabled = true", f'enabled = true\nrequire-trailers-since = "{first}"'))
    r.commit("set since", "G0H1")
    show("require-trailers-since: commit itself accepted", [FL], r.lines("g.txt"))
    show("require-trailers-since: later commit required", ["None None None F- ERR"], r.lines("h.txt"))
    r.close()


@case
def findings_order():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\n"); c = r.commit("add", "G2H1A1")   # findings minor -> F1
    show("commit A1 minor -> F1", ["G2 H1 A1 F1", "G2 H1 A1 F1"], r.lines("f.txt"))
    r.write("reviews/r1.toml", f'[[attestations]]\ncommit = "{c}"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol (OpenAI), https://x.invalid/r"\nAI-Review-Findings = "none"\n')
    r.commit("review", "none")
    show("later commit attestation A2 none -> F0", ["G2 H1 A2 F0", "G2 H1 A2 F0"], r.lines("f.txt"))
    # a later A1 review of the whole file with findings major: newest counts (level stays A2, findings F2)
    blob = r.git("rev-parse", "HEAD:f.txt")
    r.write("reviews/r2.toml", f'[[attestations]]\npath = "f.txt"\nblob = "{blob}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "major"\n')
    r.commit("review 2", "none")
    show("newest review counts, not highest", ["G2 H1 A2 F2", "G2 H1 A2 F2"], r.lines("f.txt"))
    r.write("f.txt", "a\nB\n"); r.commit("edit", "G0H1")
    show("changed line -> F-", ["G2 H1 A2 F2", "G0 H1 A0 F-"], r.lines("f.txt"))
    r.close()


@case
def findings_at_older_content():
    """An attestation --at an older version recorded after a review of the current file doesn't replace it."""
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\n"); r.commit("add", "G0H1")
    old = r.git("rev-parse", "HEAD:f.txt")
    r.write("f.txt", "a\nb\nc\n"); r.commit("add c", "G0H1")
    new = r.git("rev-parse", "HEAD:f.txt")
    r.write("reviews/r1.toml", f'[[attestations]]\npath = "f.txt"\nblob = "{new}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "minor"\n')
    r.commit("review new", "none")
    r.write("reviews/r2.toml", f'[[attestations]]\npath = "f.txt"\nblob = "{old}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "critical"\n')
    r.commit("review old, later", "none")
    show("review of newer content wins over later review of older content",
         ["G0 H1 A1 F1", "G0 H1 A1 F1", "G0 H1 A1 F1"], r.lines("f.txt"))
    r.close()


@case
def units():
    r = Repo(TOOL)
    r.write("bin16383", b"a" * 16383 + b"\0\nx\ny\n")   # NUL at offset 16383: binary
    r.write("bin16384", b"a" * 16384 + b"\0\nx\ny\n")   # NUL at offset 16384: text (3 lines)
    r.write("empty", "")
    (r.root / "link").symlink_to("one\ntwo")
    r.commit("add", "G0H1")
    show("NUL at byte 16383 -> 1 unit", ["G0 H1 A0 F-"], r.lines("bin16383"))
    show("NUL at byte 16384 -> 3 lines", ["G0 H1 A0 F-"] * 3, r.lines("bin16384"))
    show("empty -> 1 unit", ["G0 H1 A0 F-"], r.lines("empty"))
    show("symlink multiline target -> 1 unit", ["G0 H1 A0 F-"], r.lines("link"))
    r.git("mv", "bin16383", "moved"); r.commit("rename exact", "G3H1A0")
    show("binary exact rename keeps owner", ["G0 H1 A0 F-"], r.lines("moved"))
    r.git("mv", "moved", "moved2"); r.write("moved2", b"a" * 16383 + b"\0\nx\nZ\n"); r.commit("rename+edit", "G2H1A1")
    show("binary rename with edit -> new owner", ["G2 H1 A1 F1"], r.lines("moved2"))
    r.close()


@case
def text_after_binary():
    r = Repo(TOOL)
    r.write("f", b"\0head\nkeep1\nkeep2\n"); r.commit("binary", "G0H1")
    r.write("f", b"new\nkeep1\nkeep2\n"); r.commit("text", "G3H1A0")
    show("D6: text after binary follows git blame", ["G3 H1 A0 F-", "G0 H1 A0 F-", "G0 H1 A0 F-"], r.lines("f"))
    r.close()


@case
def not_landed():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nB\n"); r.commit("agent", "G3")
    r.write("f.txt", "a\nB\nc\n")  # uncommitted
    data = r.report()
    f = next(f for f in data["files"] if f["path"] == "f.txt")
    adv = sorted((tuple(p["runs"][0]), p["advisory"], p["AI-Generation"], p["Human-Review"]) for p in f["parts"])
    show("pending: G3 commit shows G3, reviews undeclared, advisory; uncommitted -> file level",
         [((1, 1), False, "G0", "H1"), ((2, 2), True, "G3", None), ((3, 3), False, "G0", "H0")], adv)
    lint = r.aisignoff("lint")
    show("pending lines fail nothing (lint exit)", 0, lint.returncode)
    r.close()


@case
def deleted_readded():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\n"); r.commit("add", "G0H1")
    blob = r.git("rev-parse", "HEAD:f.txt")
    r.write("reviews/r.toml", f'[[attestations]]\npath = "f.txt"\nblob = "{blob}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "none"\n')
    r.commit("review", "none")
    r.git("rm", "-q", "f.txt"); r.commit("delete", "G0H1")
    r.write("f.txt", "a\nb\n"); r.commit("re-add", "G3H1A0")
    # The re-added lines are owned by the re-adding commit; the checked content (same blob) had them.
    show("deleted and re-added: owner is re-adding commit, same-blob attestation covers",
         ["G3 H1 A1 F0", "G3 H1 A1 F0"], r.lines("f.txt"))
    r.close()


@case
def rename_with_edit():
    r = Repo(TOOL)
    r.write("a.txt", "".join(f"line {i}\n" for i in range(10))); r.commit("add", "G0H1")
    blob = r.git("rev-parse", "HEAD:a.txt")
    r.write("reviews/r.toml", f'[[attestations]]\npath = "a.txt"\nblob = "{blob}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "none"\n')
    r.commit("review", "none")
    r.git("mv", "a.txt", "b.txt")
    r.write("b.txt", "".join(f"line {i}\n" for i in range(10)).replace("line 5", "LINE 5")); r.commit("move+edit", "G3H1A0")
    exp = ["G0 H1 A1 F0"] * 10; exp[5] = "G3 H1 A0 F-"
    show("rename with edit: lines follow, attestation follows rename", exp, r.lines("b.txt"))
    r.close()


@case
def attest_commit_vs_blob_after_edit():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\nc\n"); c = r.commit("add", "G0H1")
    blob = r.git("rev-parse", "HEAD:f.txt")
    r.write("f.txt", "a\nB\nc\n"); r.commit("edit", "G0H1")
    r.write("reviews/r.toml", f'[[attestations]]\ncommit = "{c}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "minor"\n'
            f'\n[[attestations]]\npath = "f.txt"\nblob = "{blob}"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol (OpenAI), https://x.invalid"\nAI-Review-Findings = "none"\n')
    r.commit("review", "none")
    # commit review saw the file as at recording (newer content) -> counts after the blob review of older content
    show("commit vs blob attestation after a later edit",
         ["G0 H1 A2 F1", "G0 H1 A0 F-", "G0 H1 A2 F1"], r.lines("f.txt"))
    r.close()


@case
def attest_commit_not_on_default():
    r = Repo(TOOL)
    r.write("f.txt", "a\n"); r.commit("add", "G0H1")
    r.git("switch", "-qc", "side"); r.write("f.txt", "a\nb\n"); side = r.commit("side", "G0H1")
    r.git("switch", "-q", "main")
    r.write("reviews/r.toml", f'[[attestations]]\ncommit = "{side}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "none"\n')
    r.commit("review", "none")
    lint = r.aisignoff("lint")
    show("attestation of a commit not on default branch: lint exit 1 with message",
         (1, True), (lint.returncode, "isn't a commit of the default branch" in lint.stdout + lint.stderr))
    show("... and the line is unaffected", ["G0 H1 A0 F-"], r.lines("f.txt"))
    r.close()


@case
def squash_vs_merge_vs_rebase():
    res = {}
    for method in ("merge", "squash", "rebase"):
        r = Repo(TOOL, history=f'merge-method = "{method}"')
        r.write("f.txt", "a\nb\nc\n"); r.commit("base", "G0H1")
        r.git("switch", "-qc", "feat")
        r.write("f.txt", "a\nB\nc\n"); r.commit("agent", "G3H1A0")
        r.write("f.txt", "a\nB\nC\n"); r.commit("hand", "G0H2")
        r.git("switch", "-q", "main")
        if method == "merge":
            r.merge("feat", "G2H1A1")
        elif method == "squash":
            r.squash("feat", "G2H1A1")
        else:
            r.git("rebase", "-q", "main", "feat"); r.git("switch", "-q", "main"); r.git("merge", "-q", "--ff-only", "feat")
        res[method] = r.lines("f.txt")
        r.close()
    show("merge", ["G0 H1 A0 F-", "G3 H1 A1 F1", "G2 H1 A1 F1"], res["merge"])
    show("squash", ["G0 H1 A0 F-", "G2 H1 A1 F1", "G2 H1 A1 F1"], res["squash"])
    show("rebase", ["G0 H1 A0 F-", "G3 H1 A0 F-", "G0 H2 A0 F-"], res["rebase"])


@case
def merge_queue():
    r = Repo(TOOL)
    r.write("f.txt", "a\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "gh-readonly-queue/main/pr-1-abc")
    r.write("f.txt", "a\nb\n"); r.commit("partial on queue", "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Rev One")
    sig = (r.root / "SIGNOFF.toml").read_text()
    plain = r.aisignoff("lint").returncode
    q = r.aisignoff("lint", env={"GITHUB_REF": "refs/heads/gh-readonly-queue/main/pr-1-abc"})
    landed = r.aisignoff("lint", "--landed").returncode
    lines = r.lines("f.txt", env={"GITHUB_REF": "refs/heads/gh-readonly-queue/main/pr-1-abc"})
    show("merge queue: GITHUB_REF makes lint check as --landed (exit codes plain/queue/--landed)",
         (0, 1, 1), (plain, q.returncode, landed))
    show("merge queue: report lines as landed", ["G0 H1 A0 F-", "G0 H1 None F- ERR"], lines)
    r.close()


@case
def shallow_and_unknown():
    r = Repo(TOOL)
    r.write("f.txt", "a\nb\n"); r.commit("one", "G0H1")
    blob = r.git("rev-parse", "HEAD:f.txt")
    r.write("f.txt", "a\nb\nc\n"); r.commit("two", "G2H1A1")
    r.write("SIGNOFF.toml", (r.root / "SIGNOFF.toml").read_text() +
            f'\n[[attestations]]\npath = "f.txt"\nblob = "{blob}"\nHuman-Review = "H2"\nReviewed-by = "Jane Doe"\n')
    r.commit("attest", "G0H1")
    clone = Path(r.dir.name) / "shallow"
    r.run("git", "clone", "-q", "--depth", "2", "file://" + str(r.root), str(clone))
    import json
    rep = r.run(TOOL, "--root", str(clone), "report", "--json", check=False)
    lint = r.run(TOOL, "--root", str(clone), "lint", check=False)
    from lib import lines_of
    obs = lines_of(json.loads(rep.stdout), "f.txt") if rep.returncode == 0 else rep.stderr[:200]
    # 'two' and 'attest' are in the clone; 'one' is beyond the boundary: lines a,b -> file level raised by attestation
    show("shallow boundary lines: file level raised by attestation", ["G0 H2 A0 F-", "G0 H2 A0 F-", "G2 H1 A1 F1"], obs)
    show("shallow clone: lint fails (exit != 0)", True, lint.returncode != 0)
    r.close()


@case
def unit_written_inside_merge():
    """Rule 2 (contract §5.2): a commit inside a merge that wrote a line may raise its generation; a unit is
    'counted as one line' (§5.6). Before the merge (pending) aisignoff raises it; after landing it doesn't."""
    r = Repo(TOOL)
    r.write("f.txt", "a\n"); r.commit("base", "G0H1")
    r.git("switch", "-qc", "feat")
    r.write("f.txt", "a\nb\n"); r.write("fig.png", b"\0PNG"); r.write("empty", ""); (r.root / "link").symlink_to("t")
    r.commit("agent", "G3")
    desc = Path(r.dir.name) / "d.md"; desc.write_text(DECL["G2H1A1"])
    pre = {f: r.lines(f, "--declare-from", str(desc))[-1] for f in ("f.txt", "fig.png", "empty", "link")}
    r.git("switch", "-q", "main"); r.merge("feat", "G2H1A1")
    post = {f: r.lines(f)[-1] for f in ("f.txt", "fig.png", "empty", "link")}
    show("unit raised by branch commit: before the merge", {f: "G3 H1 A1 F1" for f in pre}, pre)
    show("unit raised by branch commit: after the merge (same content)", {f: "G3 H1 A1 F1" for f in post}, post)
    r.close()


@case
def partial_with_attestation():
    """history.md 'Partial declarations': missing review given by an attestation is no error."""
    r = Repo(TOOL)
    r.write("f.txt", "a\n"); c = r.commit("partial", "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Rev One")
    r.write("reviews/r.toml", f'[[attestations]]\ncommit = "{c}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "none"\n')
    r.commit("review", "none")
    show("partial declaration completed by an attestation", ["G0 H1 A1 F0"], r.lines("f.txt"))
    r.close()
