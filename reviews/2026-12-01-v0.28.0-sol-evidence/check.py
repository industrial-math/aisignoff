#!/usr/bin/env python3
"""Exercise aisignoff through its public CLI in isolated git repositories."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import textwrap

GATE = ".github/aisignoff-gate.toml"
SIGNOFF = """version = 4
[history]
enabled = true
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = ["Pat"]
AI-Review = "A0"
"""
HUMAN = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Pat\nAI-Review: A0\n"
WRITER = "Writer 1 (Example)"
LOW = "Independent 1 (Example)"
HIGH = "Capable 1 (Example)"
MODELS = """
[[model]]
name = "Writer"
vendor = "Example"
version = "1"
tier = 3
[[model]]
name = "Independent"
vendor = "Example"
version = "1"
tier = 1
[[model]]
name = "Capable"
vendor = "Example"
version = "1"
tier = 3
"""
RULES = """
[[develop]]
path = "**"
min-tier = 0
[[review]]
path = "**"
min-tier = { A2 = 2, A3 = 2 }
tier-diff = 0
"""
GATE_TEXT = "version = 1\ninherit = false\n" + MODELS + RULES


def assisted(writer=WRITER):
    return HUMAN.replace("G0\n", f"G3\nAssisted-by: {writer}\n")


def reviewed(*models):
    names = "".join(f"AI-Reviewed-by: {model}, https://example.invalid/review\n" for model in models)
    return assisted().replace("AI-Review: A0\n", "AI-Review: A2\n" + names + "AI-Review-Findings: none\n")


class Repo:
    def __init__(self, path, gate=GATE_TEXT, signoff=SIGNOFF):
        self.path = path
        self.path.mkdir()
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("GIT_", "GITHUB_", "GH_"))}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, AISIGNOFF_NO_CACHE="1",
                        GIT_AUTHOR_NAME="Pat", GIT_AUTHOR_EMAIL="pat@example.invalid",
                        GIT_COMMITTER_NAME="Pat", GIT_COMMITTER_EMAIL="pat@example.invalid",
                        GIT_AUTHOR_DATE="2026-12-01T10:00:00Z", GIT_COMMITTER_DATE="2026-12-01T10:00:00Z")
        self.git("init", "--initial-branch=main")
        if signoff is not None:
            self.write("SIGNOFF.toml", signoff)
        if gate is not None:
            self.write(GATE, gate)
        self.write("src/a.py", "old = 1\n")

    def invoke(self, *args, input=None):
        return subprocess.run(args, cwd=self.path, env=self.env, input=input,
                              capture_output=True, text=True, timeout=30)

    def git(self, *args):
        result = self.invoke("git", *args)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()

    def write(self, name, contents):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        return path

    def commit(self, title, declaration=HUMAN):
        self.git("add", "--all")
        self.git("commit", "-m", title, "-m", declaration)
        return self.git("rev-parse", "HEAD")

    def change(self, path="src/a.py"):
        self.git("checkout", "-b", "topic")
        self.write(path, "new = 2\n")
        self.commit("Change a file")

    def cli(self, label, expected, *args, input=None, observed=None, contains=None):
        result = self.invoke(EXE, *args, input=input)
        print(f"\n{label}\n$ aisignoff {' '.join(args)}\nexpected exit {expected}, observed {result.returncode}")
        output = result.stdout + result.stderr
        print(output.rstrip())
        if result.returncode != (expected if observed is None else observed):
            raise AssertionError(f"{label}: unexpected observed exit {result.returncode}")
        if contains and contains not in output:
            raise AssertionError(f"{label}: missing {contains!r}")
        return result

    def pr(self, label, expected, declaration, **kwargs):
        return self.cli(label, expected, "lint", "--base", "main", "--declare-from", "-",
                        input=declaration, **kwargs)


def base_rules(folder):
    repo = Repo(folder / "base-rules")
    repo.commit("Initial permissive rules")
    repo.change()
    repo.git("checkout", "main")
    repo.write(GATE, GATE_TEXT + '\n[[develop]]\npath = "src/**"\nmin-tier = 4\n')
    repo.commit("Tighten gate on main")
    repo.git("checkout", "topic")
    repo.pr("1 Stale branch bypasses current path requirement", 1, assisted(), observed=0)
    repo.git("merge", "--no-edit", "main")
    repo.pr("1 Control: incorporating main makes current path requirement take effect", 1, assisted(),
            contains="needs to write src/a.py")


def reviewer_tiers(folder):
    repo = Repo(folder / "reviewer-tiers")
    repo.commit("Initial gate")
    repo.change()
    repo.pr("2 Control: independent reviewer alone is below the gate tier", 1, reviewed(LOW),
            contains="the reviewer is tier 1")
    repo.pr("2 Writer's tier is credited to a review by a weaker independent model", 1,
            reviewed(LOW, WRITER), observed=0)
    repo.pr("2 Control: capable independent reviewer", 0, reviewed(HIGH))


def historical_writer(folder):
    repo = Repo(folder / "historical-writer")
    target = repo.commit("Land content from a formerly authorised writer", assisted("Old Writer 1 (Example)"))
    repo.cli("3 Control: plain landed lint accepts the historical writer", 0, "lint", "--strict")
    repo.git("checkout", "-b", "topic")
    repo.write("reviews/check.md", "# Evidence of the independent review\n")
    repo.cli("3 Write a capable independent A2 record", 0, "attest", "--commit", target, "-a", "A2",
             "--findings", "none", "--ai-reviewed-by", f"{HIGH}, reviews/check.md", "--to", "reviews/check.toml")
    repo.commit("Propose the review")
    repo.pr("3 Review-only PR rechecks the historical writer against today's ranking", 0, "", observed=1,
            contains="Old Writer 1 (Example)' isn't a model")
    repo.git("checkout", "main")
    repo.git("merge", "--ff-only", "topic")
    repo.cli("3 Control: the same record is accepted once landed", 0, "lint", "--strict")


def file_scopes(folder):
    for name, signoff in (
        ("file-only", SIGNOFF.replace("[history]\nenabled = true\n", "")),
        ("override", SIGNOFF + 'precedence = "override"\n'),
        ("no-signoff", None),
    ):
        repo = Repo(folder / name, GATE_TEXT + '\n[[develop]]\npath = "src/**"\nmin-tier = 4\n', signoff)
        repo.commit("Initial strict path gate")
        repo.change()
        repo.pr(f"4 {name} mode skips the changed path's gate rule", 1, assisted(), observed=0)


def write_commands(folder):
    repo = Repo(folder / "write-commands")
    target = repo.commit("Initial gate")
    repo.git("checkout", "-b", "topic")
    repo.write("reviews/check.md", "# Evidence of the review\n")
    repo.cli("5 attest writes an unranked reviewer", 2, "attest", "--commit", target, "-a", "A2",
             "--findings", "none", "--ai-reviewed-by", "Unranked 1 (Example), reviews/check.md", "--to",
             "reviews/check.toml", observed=0)
    repo.cli("5 annotate writes an unranked writer", 2, "annotate", "src/a.py", "-g", "G3",
             "--assisted-by", "Unranked 1 (Example)", "-H", "H0", "--reviewed-by", "Pat", "-a", "A0", observed=0)
    repo.cli("5 correct writes an unranked writer", 2, "correct", "HEAD", "-g", "G3",
             "--assisted-by", "Unranked 1 (Example)", observed=0)
    (repo.path / "reviews/check.md").unlink()
    (repo.path / "reviews/check.toml").unlink()
    repo.commit("Propose the new annotation and correction")
    repo.pr("5 PR gate also accepts an unranked correction of landed content", 1, HUMAN, observed=0)


def invalid_gate(folder):
    repo = Repo(folder / "invalid-gate", GATE_TEXT.replace('path = "**"', 'path = 17', 1))
    repo.commit("Invalid path type")
    repo.cli("7 Control: record lint ignores malformed gate", 0, "lint", "--strict")
    repo.change()
    repo.pr("7 Integer path throws an internal TypeError", 2, assisted(), observed=3,
            contains="TypeError: 'int' object is not iterable")


def org_fetch(folder):
    repo = Repo(folder / "org-fetch", gate=None)
    repo.commit("Inherit organisation gate only")
    repo.change()
    repo.git("remote", "add", "origin", "https://github.com/example-org/example-project.git")
    fake_gh = repo.write(".git/review-bin/gh", textwrap.dedent("""\
        #!/bin/sh
        case "$1|$2|$3|$4" in
          'api|-H|Accept: application/vnd.github.raw|repos/example-org/.github/contents/aisignoff/gate.toml') ;;
          *) printf 'unexpected gh arguments\\n' >&2; exit 99 ;;
        esac
        if [ "$REVIEW_HTTP" = 200 ]; then
          cat "$REVIEW_GATE"
        else
          printf 'gh: Not Found (HTTP 404)\\n' >&2
          exit 1
        fi
        """))
    fake_gh.chmod(0o755)
    ranked_gate = repo.write(".git/org-gate.toml", "version = 1\n" + MODELS + RULES)
    repo.env.update(PATH=f"{fake_gh.parent}:{repo.env['PATH']}", REVIEW_GATE=str(ranked_gate), REVIEW_HTTP="200")
    declaration = assisted("Unranked 1 (Example)")
    repo.pr("6 Control: readable org ranking rejects an unranked writer", 1, declaration,
            contains="isn't a model of the gate's ranking")
    repo.env["REVIEW_HTTP"] = "404"
    repo.pr("6 An inaccessible private org gate can look absent to gh", 2, declaration, observed=0)
    # Force the urllib fallback without making a network request.
    fake_gh.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    stub = repo.write(".git/review-python/sitecustomize.py", textwrap.dedent("""\
        import os
        from urllib.error import HTTPError
        import urllib.request

        def stub(request, timeout):
            base = "https://api.github.com/repos/example-org/.github/contents/"
            assert request.full_url == base + "aisignoff/gate.toml"
            status = int(os.environ["REVIEW_HTTP"])
            if status == 200:
                return open(os.environ["REVIEW_GATE"], "rb")
            raise HTTPError(request.full_url, status, "simulated response", {}, None)

        urllib.request.urlopen = stub
        """))
    repo.env.update(PYTHONPATH=str(stub.parent), REVIEW_HTTP="200")
    repo.pr("6 Control: direct API returns the organisation gate", 1, declaration,
            contains="isn't a model of the gate's ranking")
    repo.env["REVIEW_HTTP"] = "403"
    repo.pr("6 Control: direct API returns 403 and fails closed", 2, declaration,
            contains="can't be read")
    repo.env["REVIEW_HTTP"] = "404"
    repo.pr("6 Direct API also treats a permission-masked 404 as no gate", 2, declaration, observed=0)


def old_a2_box(folder):
    repo = Repo(folder / "old-a2-box", gate=None)
    repo.commit("Initial configuration")
    repo.write("src/a.py", "changed = 2\n")
    repo.commit("Land a review in the old checkbox format", textwrap.dedent("""\
        - [x] **G3** AI-autonomous
        - [x] **Writer 1** (Example)
        - [x] **H0** Checked the result
        - [ ] **A0** No AI review
        - [ ] **A1** The generating session checked its own work
        - [x] **A2** A new session checked it
        - [ ] **A3** A different model reviewed it
        """))
    if BASELINE:
        repo.env["PYTHONPATH"] = BASELINE
        repo.cli("9 v0.27.0 control: old A2 tick passes landed lint", 0, "lint", "--strict")
        data = json.loads(repo.invoke(EXE, "report", "--json").stdout)
        level = next(row["AI-Review"] for row in data["files"] if row["path"] == "src/a.py")
        print(f"v0.27.0 report --json: src/a.py AI-Review is {level}")
        assert level == "A1"
        repo.env.pop("PYTHONPATH")
    repo.cli("9 Old A2 tick loses its inferred reviewer", 0, "lint", "--strict", observed=1,
             contains="A2 needs AI-Reviewed-by")
    repo.cli("9 The same declaration fails without strict mode", 0, "lint", observed=1,
             contains="A2 needs AI-Reviewed-by")


def record_controls(folder):
    repo = Repo(folder / "record-controls", gate=None)
    target = repo.commit("Initial declaration")
    repo.git("checkout", "-b", "topic")
    report = repo.write("reviews/check.md", "# Review report\n")
    repo.cli("Record control: create an A2 record", 0, "attest", "--commit", target, "-a", "A2",
             "--findings", "none", "--ai-reviewed-by", f"{HIGH}, reviews/check.md", "--to", "reviews/check.toml")
    repo.commit("Landable review")
    repo.pr("Record control: new review with report", 0, "")
    report.unlink()
    repo.pr("Record control: a report missing from a new review fails", 1, "", contains="report")
    repo.write("reviews/check.md", "# Review report\n")
    repo.git("checkout", "main")
    repo.git("merge", "--ff-only", "topic")
    report.unlink()
    repo.commit("Remove report after landing")
    repo.cli("Record control: deleting an already landed report leaves strict lint passing", 0, "lint", "--strict")
    repo.write("SIGNOFF.toml", SIGNOFF.replace("version = 4", "version = 3"))
    repo.cli("Record control: version 3 produces a conversion diagnostic", 2, "lint", contains="convert it once")


def partial_init(folder):
    repo = Repo(folder / "partial-init", gate=None, signoff=None)
    repo.write(".github", "existing regular file\n")
    repo.commit("Existing .github file")
    repo.cli("8 init fails after creating SIGNOFF.toml", 2, "init", "--no-agents-md", contains="Created")
    if not (repo.path / "SIGNOFF.toml").is_file():
        raise AssertionError("expected partial SIGNOFF.toml")
    print("SIGNOFF.toml exists after failed init")
    (repo.path / ".github").rename(repo.path / "previous-github-file")
    repo.cli("8 Retrying init now refuses the partially initialised project", 2, "init", "--no-agents-md",
             contains="already exists")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("usage: python3 check.py /path/to/aisignoff [/path/to/v0.27.0/src]")
    EXE = str(Path(sys.argv[1]).resolve(strict=True))
    BASELINE = str(Path(sys.argv[2]).resolve(strict=True)) if len(sys.argv) == 3 else None
    with tempfile.TemporaryDirectory(prefix="aisignoff-review-", dir="/tmp") as tmp:
        folder = Path(tmp)
        for test in (base_rules, reviewer_tiers, historical_writer, file_scopes, write_commands,
                     org_fetch, invalid_gate, partial_init, old_a2_box, record_controls):
            test(folder)
