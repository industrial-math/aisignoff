import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

CHECKOUT = Path(__file__).resolve().parents[2]
G0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Morgan\nAI-Review: A0"
G3 = G0.replace("G0\n", "G3\nAssisted-by: Writer 1 (Example)\n", 1)
BASE = '''version = 4
[history]
enabled = true
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Morgan"
AI-Review = "A0"
'''
CLI = ["uv", "run", "--locked", "aisignoff"]


class Repo:
    def __init__(self, path, config=BASE):
        self.path = path
        self.cache = False
        path.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Morgan")
        self.git("config", "user.email", "morgan@example.invalid")
        self.write("SIGNOFF.toml", config)

    def invoke(self, args, stdin=None):
        env = {
            k: v for k, v in os.environ.items()
            if not k.startswith(("GIT_", "GITHUB_")) and k != "UV_NATIVE_TLS"
        }
        env.update({
            "UV_PROJECT": str(CHECKOUT),
            "UV_NO_PROGRESS": "1",
            "UV_SYSTEM_CERTS": "true",
            "AISIGNOFF_NO_CACHE": "0" if self.cache else "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_DATE": "2026-12-03T00:00:00+00:00",
            "GIT_COMMITTER_DATE": "2026-12-03T00:00:00+00:00",
        })
        return subprocess.run(args, cwd=self.path, input=stdin, text=True, capture_output=True, env=env)

    def git(self, *args):
        p = self.invoke(["git", *args])
        if p.returncode:
            raise RuntimeError(f"{shlex.join(args)}: {p.stderr}")
        return p.stdout.strip()

    def write(self, name, content):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def commit(self, title, body=None):
        self.git("add", "-A")
        self.git("commit", "-qm", title, *(["-m", body] if body else []))
        return self.git("rev-parse", "HEAD")

    def cli(self, *args, stdin=None, show=True):
        p = self.invoke([*CLI, *args], stdin)
        if show or p.returncode:
            print(f"$ {shlex.join([*CLI, *args])} [exit {p.returncode}]")
            if p.stdout.strip():
                print(p.stdout.strip())
            if p.stderr.strip():
                print(p.stderr.strip())
        return p

    def lint(self, body=G0, base="main"):
        return self.cli("lint", "--base", base, "--declare-from", "-", stdin=body)

    def report(self, name, preview=False):
        args = ["report", "--json"]
        if preview:
            args += ["--declare-from", "-", "--base", "main"]
        p = self.cli(*args, stdin="" if preview else None, show=False)
        row = next(r for r in json.loads(p.stdout)["files"] if r["path"] == name)
        selected = {
            k: row[k] for k in ("AI-Generation", "Human-Review", "AI-Review", "Findings", "errors")
        }
        selected["parts"] = [
            {k: part.get(k) for k in ("runs", "AI-Generation", "Human-Review", "AI-Review", "Findings")}
            for part in row.get("parts", [])
        ]
        print(f"$ {shlex.join(['uv', 'run', '--locked', 'aisignoff', *args])} [exit {p.returncode}]")
        print(name, json.dumps(selected))
        return selected


def nested(root):
    r = Repo(root / "nested")
    r.write("base.txt", "baseline\n")
    r.commit("baseline", G0)
    r.git("switch", "-qc", "feature")
    r.git("switch", "-qc", "child")
    r.write("feature.txt", "generated result\n")
    r.commit("Add result")
    r.git("switch", "feature")
    r.git("merge", "--no-ff", "-qm", "Merge child", "-m", G3, "child")
    print("nested merge generation:", r.git("log", "-1", "--format=%b", "feature").splitlines()[0])
    r.git("switch", "--detach", "main")
    r.git("merge", "--no-ff", "-qm", "Synthetic CI merge preview", "feature")
    print("CI preview with G0 description")
    r.lint(base="HEAD^1")
    print("CI preview with G3 description")
    assert r.lint(G3, base="HEAD^1").returncode == 0
    r.git("switch", "-qc", "direct", "main")
    r.write("feature.txt", "generated result\n")
    r.commit("Directly declare a generated result", G3)
    assert r.lint().returncode == 1
    r.git("switch", "main")
    r.git("merge", "--no-ff", "-qm", "Merge feature", "-m", G0, "feature")
    r.report("feature.txt")


def review_order(root):
    r = Repo(root / "review-order")
    r.write("code.txt", "first\nsecond\n")
    sha = r.commit("Add code", G0)
    opts = ["attest", "--commit", sha, "-a", "A1", "--ai-reviewed-by", "Reviewer, new session"]
    r.cli(*opts, "--findings", "critical", "--to", "reviews/draft.toml")
    r.git("add", "reviews/draft.toml")
    r.git("mv", "reviews/draft.toml", "draft.toml")
    r.commit("Store review draft outside reviews", G0)
    r.cli(*opts, "--findings", "none", "--to", "reviews/initial.toml")
    r.commit("Record initial review", G0)
    r.report("code.txt")
    r.git("switch", "-qc", "review")
    r.cli(*opts, "--findings", "critical", "--to", "reviews/new.toml")
    draft, record = (r.path / "draft.toml").read_bytes(), (r.path / "reviews/new.toml").read_bytes()
    assert draft == record
    print("draft.toml and reviews/new.toml match byte for byte")
    r.commit("Record critical review")
    assert r.lint("").returncode == 0
    r.report("code.txt", preview=True)
    r.git("switch", "main")
    r.git("merge", "--ff-only", "review")
    r.report("code.txt")


def reuse(root):
    r = Repo(root / "reuse")
    r.write("entry.txt", "original source 1\noriginal source 2\n")
    r.commit("Add original", G0)
    r.git("mv", "entry.txt", "new-entry.txt")
    r.commit("Rename original", G0)
    r.write("entry.txt", "new shim line 1\nnew shim line 2\n")
    r.commit("Add entry shim", G0)
    r.cli("attest", "entry.txt", "-a", "A1", "--ai-reviewed-by", "Reviewer, new session",
          "--findings", "critical", "--to", "reviews/shim.toml")
    r.commit("Review shim")
    r.report("entry.txt")
    r.write("entry.txt", "new shim line 1\nedit shim line 2\n")
    r.commit("Edit second line of shim", G0)
    r.cli("lint")
    r.report("entry.txt")
    r.cli("gc", "--dry-run")


def excluded(root):
    r = Repo(root / "excluded", BASE.replace("version = 4", 'version = 4\nexclude = ["hidden/**"]'))
    r.write("visible.txt", "visible line\n")
    r.commit("Initial", G0)
    r.write("hidden/code.txt", "hidden line\n")
    sha = r.commit("Add hidden line", G0)
    r.cli("correct", sha, "-g", "G3", "--assisted-by", "Writer 1 (Example)")
    r.commit("Land correction")
    r.cli("gc", "--dry-run")
    r.git("switch", "-qc", "remove-record")
    r.write("SIGNOFF.toml", BASE.replace("version = 4", 'version = 4\nexclude = ["hidden/**"]'))
    r.commit("Remove record of hidden code")
    r.lint()
    r.git("switch", "-qc", "keep-record", "main")
    path = r.path / "SIGNOFF.toml"
    original = path.read_text()
    r.write("SIGNOFF.toml", original.replace('exclude = ["hidden/**"]\n', "", 1))
    r.commit("Lift exclusion with correction")
    r.report("hidden/code.txt")
    r.git("switch", "-qc", "lift-after-delete", "remove-record")
    r.write("SIGNOFF.toml", BASE)
    r.commit("Lift exclusion without correction")
    r.report("hidden/code.txt")


def path_review(root):
    r = Repo(root / "path-review")
    r.write(".github/aisignoff-gate.toml", '''version = 1
inherit = false
[[model]]
name = "Reviewer"
vendor = "Example"
version = "1"
tier = 1
[[develop]]
path = "**"
[[review]]
path = "**"
min-tier = { A2 = 2 }
[[review]]
path = "docs/**"
min-tier = { A2 = 1 }
''')
    r.write("docs/guide.txt", "documentation\n")
    r.commit("Set a different tier for docs", G0)
    r.git("switch", "-qc", "review")
    r.write("reviews/report.md", "Reviewed docs/guide.txt.\n")
    name = "Reviewer 1 (Example), new session, reviews/report.md"
    r.cli("attest", "docs/guide.txt", "-a", "A2", "--ai-reviewed-by", name,
          "--findings", "none", "--to", "reviews/docs.toml")
    blob = r.git("rev-parse", "HEAD:docs/guide.txt")
    r.write("reviews/docs.toml", f'''[[attestations]]
path = "docs/guide.txt"
blob = "{blob}"
AI-Review = "A2"
AI-Reviewed-by = "{name}"
AI-Review-Findings = "none"
''')
    r.commit("Record review")
    r.lint("")

def binary_boundary(root):
    r = Repo(root / "binary-boundary")
    r.write("pkg/SIGNOFF.toml", BASE)
    (r.path / "original.bin").write_bytes(b"\0binary\n")
    r.write("original.txt", "some ordinary text\n")
    r.commit("Initial", G3)
    r.git("mv", "original.bin", "pkg/asset.bin")
    r.git("mv", "original.txt", "pkg/asset.txt")
    r.commit("Move files under pkg", G0)
    print(r.git("diff-tree", "-r", "-M", "--no-commit-id", "--name-status", "HEAD^", "HEAD"))
    r.report("pkg/asset.bin")
    r.path /= "pkg"
    r.report("asset.bin")
    r.report("asset.txt")
    print("Enable the shared blame cache and run from pkg before rerunning from the root")
    r.cache = True
    r.report("asset.bin")
    r.path = r.path.parent
    r.report("pkg/asset.bin")

def readded_record(root):
    r = Repo(root / "readded")
    r.write(".github/aisignoff-gate.toml", '''version = 1
inherit = false
[[model]]
name = "Reviewer"
vendor = "Example"
version = "1"
tier = 1
[[develop]]
path = "**"
[[review]]
path = "**"
[[review]]
path = "src/**"
min-tier = { A2 = 2 }
''')
    r.write("src/code.txt", "original\n")
    first = r.commit("Write the original line", G0)
    reviewer = "Reviewer 1 (Example)"
    assert r.cli("attest", "--commit", first, "src/code.txt", "-a", "A1", "--findings", "none",
                 "--ai-reviewed-by", reviewer, "--to", "reviews/code.toml").returncode == 0
    r.commit("Record original review")
    r.write("src/code.txt", "replacement\n")
    second = r.commit("Rewrite the line", G0)
    assert r.cli("gc").returncode == 0
    r.commit("Land garbage collection")
    r.git("switch", "-qc", "review")
    r.write("reviews/second-report.md", "Reviewed src/code.txt after the rewrite.\n")
    reviewer += ", new session, reviews/second-report.md"
    assert r.cli("attest", "--commit", second, "src/code.txt", "-a", "A2", "--findings", "none",
                 "--ai-reviewed-by", reviewer, "--to", "reviews/code.toml").returncode == 0
    r.commit("Review the replacement line")
    r.lint("")
    r.report("src/code.txt", preview=True)
    r.git("mv", "reviews/code.toml", "reviews/new-name.toml")
    r.git("commit", "--amend", "--no-edit", "-q")
    r.lint("")


CASES = {
    "nested": nested,
    "review_order": review_order,
    "readded_record": readded_record,
    "reuse": reuse,
    "binary_boundary": binary_boundary,
    "excluded": excluded,
    "path_review": path_review,
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reproduce the release review findings in scratch Git repositories.")
    parser.add_argument("cases", nargs="*", metavar="CASE", help=f"Defaults to all. Available: {', '.join(CASES)}")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="aisignoff-0286-", dir="/tmp") as tmp:
        for name in args.cases or CASES:
            if name not in CASES:
                parser.error(f"unknown case: {name}")
            print(f"\n--- {name} ---", flush=True)
            CASES[name](Path(tmp))
