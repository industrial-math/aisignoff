"""Black-box comparisons for aisignoff 0.27.0. Pass the installed aisignoff executable."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

EXE = Path(sys.argv[1]).absolute()
CHECKOUT = Path(__file__).resolve().parents[2]
BASELINE = """version = 4
[history]
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H0"
AI-Review = "A0"
Reviewed-by = "Lee"
"""
G0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Lee\nAI-Review: A0"
G3 = G0.replace("G0", "G3\nAssisted-by: Claude Opus")
REVIEW = "GPT Sol, reviews/report.md"
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_DATE="2026-11-30T12:00:00Z", GIT_COMMITTER_DATE="2026-11-30T12:00:00Z")
for var in ("GITHUB_REF", "GITHUB_EVENT_PATH", "AISIGNOFF_NO_CACHE"):
    ENV.pop(var, None)


def run(*args, stdin="", ok=True, env=None):
    p = subprocess.run(args, input=stdin, env=ENV | (env or {}), capture_output=True, text=True)
    if ok:
        p.check_returncode()
    return p


def git(*args):
    return run("git", *args).stdout.strip()


def cli(*args, **kw):
    return run(EXE, *args, **kw)


def write(name, text):
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(title, body=None):
    git("add", "-A")
    git("commit", "-qm", title, *(["-m", body] if body else []))


def init(cfg=BASELINE, text="original\n", body=G0):
    git("init", "-qb", "main")
    git("config", "user.name", "Lee")
    git("config", "user.email", "lee@example.invalid")
    write("SIGNOFF.toml", cfg)
    write("f", text)
    commit("Initial content", body)


def file_info(path="f", **kw):
    return next(f for f in json.loads(cli("report", "--json", **kw).stdout)["files"] if f["path"] == path)


def gate(body=G0, *opts):
    return cli("lint", "--base", "main", "--declare-from", "-", *opts, stdin=body, ok=False)


def record(model=REVIEW, name="reviews/check.toml", findings="none"):
    write("reviews/report.md", "Scratch review report\n")
    return cli("attest", "f", "-a", "A2", "--findings", findings, "--ai-reviewed-by", model, "--to", name)


def show(label, p):
    print(label, f"(exit {p.returncode})")
    print((p.stdout + p.stderr).strip())


def resurrect():
    init(text="keep\nold\n")
    record()
    commit("Reviewed")
    for value in ("new", "old"):
        write("f", f"keep\n{value}\n")
        commit(f"Write {value}", G0)
        for cache in ("0", "1"):
            parts = file_info(env={"AISIGNOFF_NO_CACHE": cache})["parts"]
            print(value, f"NO_CACHE={cache}", [(p["runs"], p["AI-Review"], p["Findings"]) for p in parts])


def record_gate():
    init(body=G3)
    git("switch", "-qc", "topic")
    model = "Claude Opus, reviews/report.md"
    write("reviews/report.md", "Fixture\n")
    body = G3.replace("AI-Review: A0", f"AI-Review: A2\nAI-Reviewed-by: {model}\nAI-Review-Findings: none")
    write("extra", "one line")
    show("Same-model description", gate(body))
    Path("extra").unlink()
    record(model)
    commit("Record the review")
    show("Same-model record", gate(""))
    print("Record on f:", file_info()["AI-Review"])


def markers():
    init()
    write("AGENTS.md", "# Local policy\nThe generated section starts with `<!-- aisignoff:begin -->`.\n\nKeep this unique project rule.\n")
    for i in range(2):
        show(f"Refresh {i+1}", cli("guide", "--agents-md"))
        print("Unique rule present:", "Keep this unique project rule." in Path("AGENTS.md").read_text())


def paths():
    init(cfg=BASELINE.replace("[history]\n", ""))
    Path("back").symlink_to(".")
    show("Annotate one symlink", cli("annotate", "back", "-g", "G3", "-H", "H1", "-a", "A0",
                                      "--assisted-by", "Claude Opus", "--reviewed-by", "Lee"))
    print("Unrelated f:", file_info()["AI-Generation"])


def ignored():
    init(cfg=BASELINE.replace('path = "**"', 'path = "f"'))
    write("local.txt", "untracked, no annotation")
    show("Control", cli("lint", ok=False))
    with tempfile.TemporaryDirectory(dir="/tmp") as cfg:
        config = Path(cfg) / "gitconfig"
        excludes = Path(cfg) / "ignore"
        excludes.write_text("local.txt\n")
        config.write_text(f"[core]\n excludesFile = {excludes}\n")
        show("Global excludesFile", cli("lint", env={"GIT_CONFIG_GLOBAL": str(config)}, ok=False))


def pending():
    init(cfg="version = 4\n[history]\n")
    git("switch", "-qc", "feature")
    write("new", "new line\n")
    commit("Feature with no trailers")
    show("No description", cli("lint", ok=False))
    show("With description", gate())


def mixed():
    valid = G0.replace("A0", "A1\nAI-Reviewed-by: GPT Sol\nAI-Review-Findings: critical")
    init(text="keep\nmore\n", body=valid)
    write("f", "keep\nmore\nnew\n")
    commit("Missing AI reviewer", G0.replace("A0", "A2"))
    r = file_info()
    print("Flat findings:", r["Findings"], "declared severity:", r["AI-Review-Findings"])
    print("Parts:", [(p["lines"], p["Findings"], p["errors"]) for p in r["parts"]])


def named_record():
    init()
    git("switch", "-qc", "check")
    record(name='reviews/a"b.toml')
    commit("New record and report together")
    show("PR check", gate(""))
    git("switch", "-q", "main")
    git("merge", "--no-ff", "-qm", "Land the review", "check")
    show("Landed check", cli("lint", ok=False))


def branch():
    init()
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    git("switch", "-qc", "master")
    write("f", "feature line\n")
    commit("Only on the feature branch", G3)
    show("Feature named master", gate())
    git("branch", "-m", "topic")
    show("Same feature named topic", gate())


def migrate():
    old = G0.replace("A0", "A2\nAI-Reviewed-by: Model X, new session")
    init(BASELINE.replace("version = 4", "version = 3"), body=old)
    git("switch", "-qc", "upgrade")
    script = CHECKOUT / "examples/convert-to-version-4.py"
    show("Supported converter", run(EXE.parent / "python", script))
    show("Migration PR", gate(G0, "--allow-policy-change"))


def badge():
    init(body=G3.replace("AI-Review: A0", "AI-Review: A2\nAI-Reviewed-by: Claude Opus, new session"))
    with tempfile.TemporaryDirectory(dir="/tmp") as out:
        show("Commit badge", cli("badge", "--commits", "--out", out))
        print("AI review badge:", json.loads((Path(out) / "ai-review.json").read_text())["message"])
        write("SIGNOFF.toml", BASELINE.replace("[history]", '[history]\ndefault-branch = "missing"'))
        show("Invalid default branch, ordinary report", cli("report", ok=False))
        show("Invalid default branch, commit badge", cli("badge", "--commits", "--out", out, ok=False))


def merge_example():
    init()
    git("switch", "-qc", "topic")
    write("branch", "feature work\n")
    commit("Agent", G3)
    pr = G3.replace("G3", "G2")
    show("Before merge", gate(pr))
    git("switch", "-q", "main")
    git("merge", "--no-ff", "-qm", "Land feature\n\n" + pr, "topic")
    print("Landed generation:", file_info("branch")["AI-Generation"])


def quickstart():
    init()
    md = (CHECKOUT / "docs/getting-started.md").read_text()
    snippet = md.split("3. Declare the levels", 1)[1].split("```")[1]
    from textwrap import dedent
    show("Quick-start step 3 followed by step 4", gate(dedent(snippet)))


def modern_boxes():
    init(cfg=BASELINE.replace("version = 4", "version = 3"))
    git("switch", "-qc", "feature")
    write("f", "changed line\n")
    commit("Feature")
    body = ("- [x] **G0** Human\n- [x] **H0** Checked\n"
            "- [x] **A1** A new AI session checked it. Model: GPT Sol\n"
            "AI-Review-Findings: critical\n")
    show("Modern boxes in a v3 project", gate(body, "--author", "Lee"))
    preview = json.loads(cli("report", "--json", "--base", "main", "--author", "Lee",
                             "--declare-from", "-", stdin=body).stdout)["files"][0]
    print("Preview:", preview["AI-Review"], preview["Findings"])
    git("switch", "-q", "main")
    git("merge", "--no-ff", "-qm", "Land the new boxes\n\n" + body, "feature")
    landed = file_info()
    print("Landed:", landed["AI-Review"], landed["Findings"])


def permissions_only():
    init(text="", body=G3)
    print("Initial blob and generation:", git("rev-parse", "HEAD:f"), file_info()["AI-Generation"])
    Path("f").chmod(0o755)
    commit("Executable bit only", G0)
    print("New blob and generation:    ", git("rev-parse", "HEAD:f"), file_info()["AI-Generation"])


def conflicting_axis():
    init(body=G0 + "\nHuman-Review: H2")
    show("Before correction", cli("lint", ok=False))
    show("Correct only the conflicting axis", cli("correct", "HEAD", "-H", "H2", "--reviewed-by", "Lee", ok=False))
    show("After correction attempt", cli("lint", ok=False))


def deletion_panel():
    import re
    init(text="first\nsecond\n")
    write("f", "first\n")
    with tempfile.TemporaryDirectory(dir="/tmp") as dst:
        out = Path(dst) / "report.html"
        cli("report", "--html", out, "--since", "HEAD", "--with-source")
        data = json.loads(out.read_text().split('id="data">', 1)[1].split("</script>", 1)[0])
        node = next(n for n in data["tree"]["children"] if n["name"] == "f")
        print("File added, removed, changed:", node["added"], node["removed"], node["changed"])
        dom = run("chromium", "--headless", "--no-sandbox", "--use-angle=swiftshader",
                  "--enable-unsafe-swiftshader", "--disable-background-networking",
                  "--user-data-dir=" + dst + "/profile", "--dump-dom", out.as_uri() + "#file=f")
        print("Rendered file hint:", re.findall(r'<span class="hint">([^<]+ since HEAD)</span>', dom.stdout))


def bot_history():
    init()
    write("f", "landed bot change\n")
    git("add", "f")
    boxes = "- [x] **G0** Human\n- [x] **H0** Checked\n- [x] **A0** None"
    run("git", "commit", "-qm", "Change\n\n" + boxes,
        env={"GIT_AUTHOR_NAME": "example[bot]", "GIT_AUTHOR_EMAIL": "bot@example.invalid"})
    show("Landed bot, no responsible person", cli("lint"))
    print("Human reviewer:", file_info()["Reviewed-by"])


def form_review():
    # Use the suite's GitHub dry-run transport to exercise the shipped workflow script locally.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(CHECKOUT / "tests"))
    import test_signoff_request as fixture
    checkout = fixture.checkout.__wrapped__(Path.cwd())
    bindir = Path.cwd() / "bin"
    bindir.mkdir()
    (bindir / "aisignoff").symlink_to(EXE)
    args = dict(paths="results/fit.csv", ai="A2", ai_by="GPT Sol, https://example.invalid/review",
                findings="minor", human="H1", responsible="Lee")
    for kind in ("Raise the review", "Declare files"):
        args.update(kind=kind, gen="G0" if kind == "Declare files" else "")
        result, feedback = fixture.request(checkout, fixture.form(**args),
                                           PATH=str(bindir) + os.pathsep + os.environ["PATH"])
        print(kind, "exit", result.returncode, "refusal:",
              "is recorded by the reviewer in the review folder" in feedback)
        cfg = (checkout / "work/SIGNOFF.toml").read_text()
        print("A2 annotation present:", 'AI-Review = "A2"' in cfg)
        if result.returncode == 0:
            body = feedback.split("----- POST /repos/org/repo/pulls\n", 1)[1].split("\n----- ", 1)[0].split("\n", 2)[2]
            os.chdir(checkout / "work")
            try:
                show("Dispatched file check", cli("lint", ok=False))
                show("Check the generated PR description", cli("lint", "--base", "origin/main",
                     "--declare-from", "-", "--author", "github-actions[bot]", stdin=body, ok=False))
            finally:
                os.chdir(checkout)


def guard():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(CHECKOUT / "tests"))
    import test_guards as fixture
    init(cfg=fixture.TOML)
    fixture.scenario_text(Path.cwd())
    git("switch", "-q", "--detach", "main")
    git("merge", "-q", "--no-ff", "pr", "-m", "Merge preview")
    show("Validate the suite's actual scenario_text preview",
         cli("lint", "--base", "HEAD^1", "--declare-from", "-", stdin=fixture.DESCRIPTION, ok=False))


def ancestor_check():
    # Predicate trace on a path double. No links, external file reads, or report publication.
    from unittest.mock import MagicMock
    from aisignoff.visualize import _source
    root, leaf = MagicMock(), MagicMock()
    root.__truediv__.return_value = leaf
    leaf.is_symlink.return_value = False
    leaf.read_bytes.return_value = b"fixture"
    print("Leaf predicate trace:", _source(root, "dir/leaf"))
    print("Calls:", leaf.mock_calls)


def gc_revert():
    parent = Path.cwd()
    for collect in (False, True):
        scratch = parent / str(collect)
        scratch.mkdir()
        os.chdir(scratch)
        init(text="old\n")
        record()
        commit("Record")
        write("f", "changed\n")
        commit("Replace every line", G0)
        show("All lines replaced", cli("gc", "--dry-run"))
        if collect:
            show("Collect", cli("gc"))
            commit("Collect records")
        write("f", "old\n")
        commit("Restore original bytes", G0)
        info = file_info()
        print("gc", collect, "after restoring:", info["AI-Review"], info["Findings"])
        os.chdir(parent)


def delete_generation():
    init(text="keep\ndrop\n")
    git("switch", "-qc", "feature")
    write("f", "keep\n")
    commit("G3 deletion", G3)
    show("G0 description of G3 deletion", gate())


def restate():
    init()
    target = git("rev-parse", "HEAD")
    git("switch", "-qc", "restate")
    cfg = BASELINE + (f'\n[[commits]]\ncommit = "{target}"\nAI-Review = "A1"\n'
                      'AI-Reviewed-by = "GPT Sol"\nAI-Review-Findings = "major"\n')
    write("SIGNOFF.toml", cfg)
    show("Restate findings in a new correction", gate())


def signoff_help():
    init()
    help_text = cli("attest", "--help").stdout
    print(help_text[help_text.rindex("  --signoff"):].strip())
    show("Use the advertised option", cli("attest", "f", "-a", "A1", "--findings", "none",
         "--ai-reviewed-by", "GPT Sol", "--signoff", ok=False))


def main():
    cases = (resurrect, record_gate, markers, paths, ignored, pending, mixed, named_record,
             branch, migrate, badge, merge_example, quickstart, modern_boxes, permissions_only,
             conflicting_axis, deletion_panel, bot_history, form_review, guard, ancestor_check,
             gc_revert, delete_generation, restate, signoff_help)
    if len(sys.argv) > 2:
        selected = set(sys.argv[2:])
        if selected - {case.__name__ for case in cases}:
            raise SystemExit("Unknown case name")
        cases = tuple(case for case in cases if case.__name__ in selected)
    print(cli("--version").stdout.strip(), git("--version"), sys.version.split()[0])
    original = Path.cwd()
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="astra-" + case.__name__ + "-", dir="/tmp") as tmp:
            os.chdir(tmp)
            try:
                print(f"\n--- {case.__name__} ---")
                case()
            finally:
                os.chdir(original)


if __name__ == "__main__":
    main()
