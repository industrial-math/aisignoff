"""Public CLI probes. Run with AISIGNOFF set to the absolute path of the CLI."""
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

CLI = os.environ.get("AISIGNOFF", "aisignoff")
CONFIG = 'version = 4\n[history]\ndefault-branch = "main"\n'
G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Sam\nAI-Review: A0"
G3 = G0.replace("G0", "G3\nAssisted-by: Tool")
env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def run(where, *cmd, check=True, **extra):
    return subprocess.run(cmd, cwd=where, env={**env, **extra}, capture_output=True,
                          text=True, check=check)


def repo(name):
    p = root / name
    p.mkdir()
    run(p, "git", "init", "-qb", "main")
    run(p, "git", "config", "user.email", "sam@example.org")
    run(p, "git", "config", "user.name", "Sam")
    return p


def commit(p, body):
    run(p, "git", "add", "-A")
    run(p, "git", "commit", "-qm", "change\n\n" + body)


def data(p, *args, **overrides):
    return json.loads(run(p, CLI, *args, **overrides).stdout)


def files(p, **overrides):
    return {f["path"]: f for f in data(p, "report", "--json", **overrides)["files"]}


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    env["XDG_CONFIG_HOME"] = str(root / "xdg")
    p = repo("monorepo")
    q = p / "pkg"
    q.mkdir()
    (q / "SIGNOFF.toml").write_text(CONFIG)
    (q / "old").write_bytes(b"\0xyz")
    commit(p, G3)
    print("binary before rename", files(q)["old"]["AI-Generation"])
    run(q, "git", "mv", "old", "new")
    commit(p, G0)
    print("binary after exact rename, want G3", files(q)["new"]["AI-Generation"])

    p = repo("users")
    (p / "SIGNOFF.toml").write_text('version = 4\n[[annotations]]\npath = "core"\nAI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Sam"\nAI-Review = "A0"\n')
    (p / "core").write_text("one\ntwo\n")
    commit(p, G0)
    (p / "draft.py").write_text("three\n")
    xdg = root / "personal" / "git"
    xdg.mkdir(parents=True)
    (xdg / "ignore").write_text("draft.py\n")
    for x in [env["XDG_CONFIG_HOME"], str(xdg.parent)]:
        print("personal ignore", sorted(files(p, XDG_CONFIG_HOME=x)),
              run(p, CLI, "lint", check=False, XDG_CONFIG_HOME=x).returncode)
    (p / "core").chmod(0)
    r = run(p, CLI, "report", "--tree", "--json", check=False)
    print("unreadable tree, want exit 2", r.returncode,
          [(f["path"], f["lines"]) for f in json.loads(r.stdout)["children"]] if r.returncode == 0 else "")
    (p / "core").chmod(0o644)

    p = repo("boxes")
    (p / "SIGNOFF.toml").write_text(CONFIG)
    (p / "text").write_text("one\n")
    boxes = "- [x] **G0**\n- [x] **H1**\n- [x] **A2** Model review completed\nAI-Review-Findings: none"
    commit(p, boxes)
    f = files(p)["text"]
    print("A2 without Model colon", f["AI-Reviewed-by"], f["Findings"], "lint", run(p, CLI, "lint", check=False).returncode)
    boxes = "- [x] **G0**\n- [x] **H1**\n- [x] **A2** Model: Example\n1. Sign checklist\nAI-Review-Findings: none"
    (p / "text").write_text("two\n")
    commit(p, boxes)
    print("reviewer before numbered list, want Example", files(p)["text"]["AI-Reviewed-by"])

    (p / "SIGNOFF.toml").write_text(CONFIG.replace('"main"', '"absent"'))
    for args in [["report", "--json"], ["badge", "--commits", "--out", str(root / "badges")]]:
        result = run(p, CLI, *args, check=False)
        print("missing default branch", args[0], result.returncode)

    p = repo("folder")
    (p / "SIGNOFF.toml").write_text(CONFIG + '[review]\ndir = "docs/./reviews"\n')
    (p / "docs/reviews").mkdir(parents=True)
    (p / "docs/reviews/report.md").write_text("Review\n")
    commit(p, G0)
    print("review folder contents in report, want []", sorted(files(p)))

    p = repo("oracle")
    (p / "SIGNOFF.toml").write_text(CONFIG)
    lines = []
    rng = random.Random(1024)
    for i in range(24):
        gen = "G3" if i % 2 else "G0"
        if i % 4 == 2:
            lines.pop(rng.randrange(len(lines)))
        for j in range(2):
            lines.insert(rng.randrange(len(lines) + 1), (f"{i}-{j}", gen))
        (p / "code").write_text("".join(s + "\n" for s, _ in lines))
        commit(p, G3 if i % 2 else G0)
        f = files(p)["code"]
        assert f == files(p, AISIGNOFF_NO_CACHE="1")["code"]
        assert f == files(p)["code"]
        by_line = {n: part["AI-Generation"] for part in f["parts"]
                   for a, b in part["runs"] for n in range(a, b + 1)}
        assert [by_line[i + 1] for i in range(len(lines))] == [gen for _, gen in lines]
        if i:
            delta = data(p, "diff", "HEAD^", "--json")["total"]
            assert delta["added"] == 2 and delta["removed"] == int(i % 4 == 2)
    print("24 incremental histories matched the independent per-line oracle in three cache runs; 23 diffs matched")

    p = repo("placeholder")
    (p / "SIGNOFF.toml").write_text(CONFIG)
    (p / "code").write_text("one\n")
    commit(p, G3.replace("Tool", "TODO").replace("Sam", "TODO"))
    for options in [(), ("--commits",)]:
        out = root / ("commit-counts" if options else "line-counts")
        run(p, CLI, "badge", *options, "--out", str(out))
        print("TODO-only names", options, {f.name: json.loads(f.read_text())["message"] for f in sorted(out.glob("*.json"))})

    p = repo("invalid-generation")
    (p / "code").write_text("one\n")
    commit(p, G3.replace("G3", "g3"))
    out = root / "invalid-generation-badges"
    run(p, CLI, "badge", "--commits", "--out", str(out))
    print("invalid generation with valid H1", json.loads((out / "ai-human-review.json").read_text())["message"])

    p = repo("prefix")
    q, s = p / "pkg", p / " pkg"
    for folder in (q, s):
        folder.mkdir()
        (folder / "SIGNOFF.toml").write_text(CONFIG)
    (q / "code").write_text("one\n")
    commit(p, G0)
    (s / "code").write_text("two\n")
    commit(p, G3)
    print("neighbor project", files(q)["code"]["AI-Generation"])
    print("leading-space project, no cache / shared cache",
          files(s, AISIGNOFF_NO_CACHE="1")["code"]["AI-Generation"],
          files(s)["code"]["AI-Generation"])

    p = repo("merge")
    (p / "SIGNOFF.toml").write_text(CONFIG)
    (p / "code").write_text("original\n")
    commit(p, G0)
    run(p, "git", "switch", "-qc", "feature")
    (p / "code").write_text("original\nnew\n")
    commit(p, G0)
    run(p, "git", "switch", "-q", "main")
    run(p, "git", "merge", "--no-ff", "-qm", "land feature\n\n" + G3, "feature")
    report = files(p)["code"]
    assert [(part["runs"], part["AI-Generation"]) for part in report["parts"]] == [([[1, 1]], "G0"), ([[2, 2]], "G3")]
    print("first-parent merge matched expected owners")
    bad = run(p, CLI, "attest", "--commit", "HEAD^2", "-H", "H3", "--reviewed-by", "Sam")
    now = run(p, CLI, "lint", check=False)
    print("attestation of merged side commit, writer / lint", bad.returncode, now.returncode,
          [line for line in now.stdout.splitlines() if "default branch" in line][:1])
    run(p, "git", "restore", "--", "SIGNOFF.toml")  # discard only the record in this temporary fixture
    (p / ".github").mkdir()
    (p / ".github/aisignoff-gate.toml").write_text(
        'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n')
    (p / ".github/pull_request_template.md").write_text(
        "- [ ] **G3**\n- [ ] **Other:**\n- [ ] **H1**\n- [ ] **A0**\n")
    body = run(p, CLI, "pr-body", "--offline", "--responsible", "sam", "--model", "Model One",
               "--model", "Model Two", "--effort", "high")
    print("two Other models in body", "Model One" in body.stdout, "Model Two" in body.stdout)
    for args in [["guide", "--role", "review"], ["template"], ["pr-body", "--offline", "--responsible", "sam"],
                 ["report", "--html", str(root / "report.html"), "--with-source", "--since", "HEAD^"],
                 ["attest", "code", "-H", "H3", "--reviewed-by", "Sam"],
                 ["correct", "HEAD", "-H", "H2", "--reviewed-by", "Sam"], ["gc", "--dry-run"]]:
        run(p, CLI, *args)
    assert (root / "report.html").stat().st_size > 10000
    p = repo("init")
    (p / "code").write_text("file\n")
    run(p, CLI, "init", "--no-agents-md")
    run(p, CLI, "annotate", "code", "-g", "G0", "-H", "H1", "--reviewed-by", "Sam", "-a", "A0")
    print("installed CLI smoke tests completed")

    p = repo("validation")
    (p / "code").write_text("one\n")
    for fragment in [
        'version = 3', 'version = 5', 'version = 4.0', 'version = true',
        'version = 4\nfuture = 1', 'version = 4\nrequires-aisignoff = "999.1"\nfuture = 1',
        'version = 4\n[review]\nextra = true', 'version = 4\n[history]\nextra = true',
        'version = 4\n[[annotations]]\npath = "code"\nextra = true',
        'version = 4\n[[commits]]\ncommit = "abcdef01"\nextra = true',
        'version = 4\n[[attestations]]\ncommit = "abcdef01"\nextra = true',
        'version = 4\n[policy.G0]\nextra = true',
    ]:
        (p / "SIGNOFF.toml").write_text(fragment + "\n")
        result = run(p, CLI, "lint", check=False)
        assert result.returncode == 2 and "Traceback" not in result.stderr, (fragment, result)
    print("12 version and unknown-key cases returned configuration errors")

    (p / "SIGNOFF.toml").write_text(CONFIG)
    commit(p, G3)
    (p / "code").write_text("two\n")
    commit(p, G0)
    shallow = root / "shallow"
    run(root, "git", "clone", "-q", "--depth=1", p.as_uri(), str(shallow))
    for options in [["lint"], ["report", "--json"], ["diff", "HEAD", "--json"], ["gc", "--dry-run"],
                    ["badge", "--out", str(root / "b")], ["badge", "--commits", "--out", str(root / "b")]]:
        result = run(shallow, CLI, *options, check=False)
        assert result.returncode == 2 and "shallow" in result.stderr, (options, result)
    print("all six history/commit-count command variants refused the shallow clone")

    p = repo("gc")
    (p / "SIGNOFF.toml").write_text(CONFIG)
    (p / "keep").write_text("original\n")
    (p / "drop").write_text("obsolete\n")
    commit(p, G0)
    run(p, CLI, "attest", "keep", "drop", "-H", "H3", "--reviewed-by", "Sam")
    commit(p, G0)
    (p / "drop").write_text("replacement\n")
    commit(p, G0)
    before = files(p)
    config_before = (p / "SIGNOFF.toml").read_bytes()
    run(p, CLI, "gc", "--dry-run")
    assert (p / "SIGNOFF.toml").read_bytes() == config_before
    run(p, CLI, "gc")
    assert files(p) == before
    assert 'path = "drop"' not in (p / "SIGNOFF.toml").read_text()
    assert 'path = "keep"' in (p / "SIGNOFF.toml").read_text()
    print("gc preserved the live attestation and every reported line after deleting the obsolete entry")
