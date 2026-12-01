"""Black-box checks for 0.28.2. Run with the path to the aisignoff executable."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

CLI = str(Path(sys.argv[1]).resolve())
BASE = '''version = 4
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H1"
Reviewed-by = "R"
AI-Review = "A0"
'''
DESC = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: R\nAI-Review: A0\n"
GATE = '''version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
'''
GFILE = ".github/aisignoff-gate.toml"


class Repo:
    def __init__(self, path, gate=GATE, config=BASE):
        self.path = path
        path.mkdir()
        self.git("init", "-qb", "main")
        self.git("config", "user.name", "Reviewer")
        self.git("config", "user.email", "r@example.invalid")
        self.put("SIGNOFF.toml", config)
        self.put(GFILE, gate)
        self.put("docs/a", "first\n")
        self.commit("baseline")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.path, text=True).strip()

    def put(self, name, text):
        p = self.path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg):
        self.git("add", ".")
        self.git("commit", "-qm", msg)
        return self.git("rev-parse", "HEAD")

    def cli(self, *args, body=None, code=0):
        p = subprocess.run([CLI, *args], cwd=self.path, text=True, input=body, capture_output=True)
        print(" ", *args, "=>", p.returncode)
        if p.returncode:
            print(" ", (p.stdout + p.stderr).splitlines()[0])
        if p.returncode == 3:
            print(" ", p.stderr.splitlines()[-1])
        assert p.returncode == code, p.stdout + p.stderr
        return p.stdout

    def lint(self, body=DESC, code=0):
        return self.cli("lint", "--base", "main", "--declare-from", "-", body=body, code=code)


def run(tmp):
    print("P1. Explicit version vs the generated template")
    rank = GATE + """
[[model]]
name = "Writer"
vendor = "Lab"
version = "6"
tier = 1
[[model]]
name = "Writer"
vendor = "Lab"
version = "6.2"
tier = 3
[[develop]]
path = "docs/**"
min-tier = 3
"""
    r = Repo(tmp / "versions", rank)
    r.cli("template", "--out", ".github/PULL_REQUEST_TEMPLATE.md")
    r.commit("template")
    r.git("switch", "-qc", "feature")
    r.put("docs/a", "second\n")
    model = "Writer 6.2.1 (Lab)"
    r.lint(DESC.replace("G0", "G2") + f"Assisted-by: {model} [effort=high]\n")
    body = r.cli("pr-body", "--offline", "--model", model, "--effort", "high")
    print("  generated", next(s for s in body.splitlines() if s.startswith("- [x]")))
    for level in ("G2", "H1", "A0"):
        body = body.replace(f"[ ] **{level}**", f"[x] **{level}**")
    r.cli("lint", "--base", "main", "--declare-from", "-", "--author", "R", body=body, code=1)

    print("P2. An annotation over one directory vs its only file")
    rule = '[[review]]\npath = "docs/a"\nmin-human = "H2"\n'
    r = Repo(tmp / "glob", GATE + rule)
    r.git("switch", "-qc", "feature")
    ann = BASE.split("[[annotations]]")[1]
    for pattern, code in (("docs/a", 1), ("docs/**", 0)):
        r.put("SIGNOFF.toml", BASE + "[[annotations]]" + ann.replace("**", pattern))
        r.lint(code=code)
        print("  annotation", pattern, "covers docs/a at H1")
    print("P3. Root-only rule on a nested file")
    r = Repo(tmp / "root-rule", GATE + rule.replace("docs/a", "*"))
    r.git("switch", "-qc", "feature")
    r.put("docs/a", "second\n")
    r.lint(code=1)

    print("P4. Regenerating an agent pointer after documenting its opening marker")
    r = Repo(tmp / "guide")
    r.cli("guide", "--agents-md")
    agents = r.path / "AGENTS.md"
    agents.write_text("Example opening marker\n```md\n<!-- aisignoff:begin -->\n```\n\n"
                      "Keep these project instructions.\n\n" + agents.read_text())
    r.cli("guide", "--agents-md")
    print("  project instructions present:", "Keep these project instructions." in agents.read_text())
    assert "Keep these project instructions." not in agents.read_text()

    print("P5. Two actual filenames and git pathspec matching on a landed binary")
    r = Repo(tmp / "units", config=BASE + "[history]\nenabled = true\n")
    for name, label in (("sample[1]", "G0"), ("sample1", "G3")):
        (r.path / name).write_bytes(b"\0data")
        r.commit(name + "\n\n" + DESC.replace("G0", label)
                 + ("Assisted-by: Writer\n" if label == "G3" else ""))
    rows = json.loads(r.cli("report", "--json"))["files"]
    got = {f["path"]: f["AI-Generation"] for f in rows if f["path"].startswith("sample")}
    print("  expected sample[1]=G0, sample1=G3; observed", got)
    assert got["sample[1]"] == "G3"

    print("P6. Invalid rule value is a configuration error")
    r = Repo(tmp / "bad-rule", GATE + 'min-human = ["H1"]\n')
    r.cli("template", code=3)

    print("P7. A PR without a SIGNOFF.toml and an unresolvable base")
    r = Repo(tmp / "no-config")
    (r.path / "SIGNOFF.toml").unlink()
    r.commit("description-only repository")
    r.cli("lint", "--base", "no-such-branch", "--declare-from", "-", body=DESC)

    r.put(GFILE, GATE + rule)
    r.commit("require H2 for docs/a")
    r.git("switch", "-qc", "feature")
    r.put("docs/a", "changed\n")
    print("  valid base, H2 rule on the only changed file, H1 declaration")
    r.lint()

    print("P8. File-mode diff with override and an explicit PR declaration")
    config = BASE.replace('path = "**"', 'path = "**"\nprecedence = "override"')
    r = Repo(tmp / "override", config=config)
    r.put("docs/a", "second\n")
    delta = json.loads(r.cli("diff", "main", "--json", "--declare-from", "-",
                             body=DESC.replace("G0", "G3") + "Assisted-by: Writer\n"))
    print("  override G0, added generation", delta["total"]["levels_added"]["AI-Generation"])
    assert delta["total"]["levels_added"]["AI-Generation"] == {"G3": 1}

    print("P9. Commit badge for a human review with no responsible human")
    r = Repo(tmp / "badge", config=BASE + "[history]\nenabled = true\n")
    r.put("docs/a", "changed\n")
    r.commit("claimed review\n\n" + DESC.replace("H1", "H3").replace("Reviewed-by: R\n", ""))
    r.cli("lint", code=1)
    badge_dir = tmp / "output"
    r.cli("badge", "--commits", "--out", str(badge_dir))
    human = json.loads((badge_dir / "ai-human-review.json").read_text())["message"]
    print("  human review badge:", human)
    assert human == "H3 100%"

    print("P10. Strict lint of a misspelled findings line")
    r = Repo(tmp / "strict", config=BASE + "[history]\nenabled = true\n")
    r.put("docs/a", "changed\n")
    r.commit("new review\n\n" + DESC.replace("A0", "A1")
             + "AI-Reviewed-by: Reviewer, new session\nAI-Review-Finding: major\n")
    print(r.cli("lint", "--strict").strip())

    r.put("docs/a", "restored\n")
    r.commit('Revert "new review"')
    print(r.cli("lint", "--strict").strip())

    print("P11. v3 configuration, using the top-level reference")
    r = Repo(tmp / "v3", config="version = 3\n")
    r.cli("lint", code=2)

    print("P12. Receipt of a review-only PR in a description-only repository")
    r = Repo(tmp / "description-only")
    (r.path / "SIGNOFF.toml").unlink()
    r.commit("no file declarations")
    r.git("switch", "-qc", "review")
    r.put("reviews/check.md", "Review text\n")
    r.lint(body="", code=1)

    print("P13. Organisation default on an unavailable Enterprise host")
    r = Repo(tmp / "org")
    (r.path / GFILE).unlink()
    r.commit("use organisation default")
    fake = tmp / "bin"
    fake.mkdir()
    gh = fake / "gh"
    gh.write_text("#!/bin/sh\necho \"lookup $3: no such host\" >&2\nexit 1\n")
    gh.chmod(0o755)
    before = os.environ["PATH"]
    os.environ["PATH"] = str(fake) + os.pathsep + before
    try:
        for host, code in (("git.example.invalid", 2), ("git404.example.invalid", 0)):
            r.git("config", "remote.origin.url", "https://" + host + "/lab/project")
            print("  DNS lookup fails on", host)
            r.lint(code=code)
    finally:
        os.environ["PATH"] = before

    print("P14. Source view for a regular text file called constructor")
    r = Repo(tmp / "browser")
    for name in ("ordinary", "constructor"):
        r.put(name, "A line of text.\n")
    r.commit("two text files")
    report = tmp / "report.html"
    r.cli("report", "--html", str(report), "--with-source")
    for name, expected in (("ordinary", True), ("constructor", False)):
        dom = subprocess.run(["chromium", "--headless", "--no-sandbox", "--use-angle=swiftshader",
                              "--enable-unsafe-swiftshader", "--disable-background-networking",
                              "--user-data-dir=" + str(tmp / "chrome"), "--dump-dom",
                              report.as_uri() + "#file=" + name], capture_output=True, text=True, check=True)
        visible = 'class="tx">A line of text.' in dom.stdout
        print("  source row rendered for", name, visible)
        assert visible == expected

    print("P15. Diagnostic for an ownerless HTTPS remote")
    r = Repo(tmp / "remote-url")
    url = "https://example-user@example.invalid/single"
    r.git("config", "remote.origin.url", url)
    result = subprocess.run([CLI, "pr-body", "--bot"], cwd=r.path, capture_output=True, text=True)
    print(" ", result.stderr.splitlines()[0])
    assert result.returncode == 0 and url in result.stderr

    print("P16. A landed file below a deprecated policy minimum")
    r = Repo(tmp / "policy", config=BASE + '[policy]\n"*" = {human = "H2"}\n')
    print(r.cli("lint").strip())

    print("P17. Reviewer instructions vs the repository ranking")
    r = Repo(tmp / "reviewer", GATE + '\n[[model]]\nname = "GPT Terra"\nvendor = "OpenAI"\nversion = "6"\ntier = 4\n')
    r.git("switch", "-qc", "feature")
    r.put("docs/a", "changed\n")
    r.put("reviews/new.md", "Independent report\n")
    guide = r.cli("guide", "--role", "review")
    print(" ", next(line for line in guide.splitlines() if "tier 3 Sonnet, Terra" in line))
    print(" ", next(line for line in guide.splitlines() if "GPT Terra 6" in line))
    r.lint(DESC.replace("A0", "A2") + "AI-Reviewed-by: GPT Terra 6 (OpenAI), reviews/new.md\nAI-Review-Findings: none\n")

    print("P18. Later A1 review when the existing level is A0 or A2")
    rank = GATE + '\n[[model]]\nname = "Reader"\nvendor = "Lab"\ntier = 1\n'
    rank += '[[review]]\npath = "docs/a"\nmin-tier = {A1 = 2}\n'
    for earlier, code in (("A0", 1), ("A2", 0)):
        r = Repo(tmp / ("previous-" + earlier), rank, BASE + "[history]\nenabled = true\n")
        r.put("docs/a", "landed content\n")
        r.put("reviews/earlier.md", "Earlier assessment\n")
        r.commit("landed\n\n" + DESC.replace("A0", earlier) + (
            "AI-Reviewed-by: Reader (Lab), reviews/earlier.md\nAI-Review-Findings: none\n" if earlier == "A2" else ""))
        r.git("switch", "-qc", "review")
        blob = r.git("rev-parse", "HEAD:docs/a")
        r.put("reviews/new.toml", f'[[attestations]]\npath = "docs/a"\nblob = "{blob}"\n'
              'AI-Review = "A1"\nAI-Reviewed-by = ["Reader (Lab), new session"]\nAI-Review-Findings = "major"\n')
        print("  earlier level", earlier, "new review of tier 1, path needs 2")
        r.lint(body="", code=code)
        if earlier == "A2":
            row = next(row for row in json.loads(r.cli("report", "--json"))["files"] if row["path"] == "docs/a")
            print("  reported review and findings", row["AI-Review"], row["Findings"])
            assert (row["AI-Review"], row["Findings"]) == ("A2", "F2")


if __name__ == "__main__":
    for key in ("GITHUB_REF", "GITHUB_EVENT_PATH"):
        os.environ.pop(key, None)
    with tempfile.TemporaryDirectory(dir="/tmp") as work:
        run(Path(work))
