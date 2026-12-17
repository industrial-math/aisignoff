"""The conformance corpus of the 1.0 contract (section 3): small histories, each built deterministically from a case
file, and the levels aisignoff must give each line of them. A 1.x release gives the same results; changing one is a
change of levels (contract 3), adding cases is free.

A case is a TOML file in cases/:

    description = "what the case shows"
    contract = "5.5"                 # the section it pins
    land = ["merge", "squash"]       # optional: build the case once per way of landing its pull requests
    root = "proj"                   # optional: project below the repository root; step paths remain repository-relative

    [[step]]                         # steps run in order
    write = { "f.py" = ["a", "b"] }  # files and their lines; {label} becomes the full hash of a labelled commit,
                                     # {blob:label:path} the blob of a file there (label HEAD: the last commit),
                                     # {blob:path} the blob of a file in the work tree (files are written in order)
    commit = "message"               # commit everything (git add -A) with this message
    label = "c1"                     # optional: name the commit for {c1}

Other steps: delete = ["f"], move = { "old" = "new" }, binary = { "x.bin" = "00ff" } (hex content), symlink =
{ "link" = "target" }, branch = "pr"
(create and switch), switch = "main", sync = "main" (merge that branch into this one, always a merge commit), land_pr = { branch = "pr", message = "..." } (merge --no-ff or squash, by the
variant), and preview = "the pull request description", which checks the change on the current branch before its
merge with check-pr --base main: its expect, lint and protection go next to it. Expect gives the levels of Candidate's
report, lint the status of Candidate (default 0), which is the exit code, and protection (optional) the status of
Protection. merge_preview = "the pull request description" checks the change as a pull request's CI run can: on a merge
of the current branch into main's tip (detached), with --preview-topic; the step returns to the branch after it. A step
has preview or merge_preview, not both.

    [expect]                         # after the last step: each file's lines as "G H A F" ("--" for none)
    "f.py" = ["G0 H1 A0 F-", "G3 H1 A0 F-"]
    lint = 0                         # optional: lint's exit code (default 0)
    mode = "history"                 # optional: report --json's mode
    [expect.reviewers]               # optional: each line's AI-Reviewed-by, joined with "; " ("" for none)
    "f.py" = ["", "GPT Sol 6.2 (OpenAI), reviews/r.md"]
    [expect.reviewed-by]             # optional: each line's Reviewed-by, the same way
    "f.py" = ["Jane"]

Every case is also checked with a blame cache carried forward from commit to commit (each commit warms it), which
must give the same result as no cache. aisignoff runs without the environment variables of the contract's section 8
(a merge queue's GITHUB_REF, an event's default branch, the host GIT_HOST names, a token for the organisation's
default), so that the results don't depend on the shell or the CI run that checks them. A key the runner doesn't
know, and an expect, lint or protection in a step without preview, are errors of the case: they would otherwise be
checked by nothing.

Every command is a process of its own, as a user's is, with its own environment and exit code. Where the system can
fork, that process is forked from one that has imported aisignoff and done nothing else (Commands), which saves
starting Python and importing the package for each of them.
"""
from __future__ import annotations

import atexit
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

CASES = Path(__file__).parent / "cases"
AXES = ("AI-Generation", "Human-Review", "AI-Review", "Findings")
NAMES = {"reviewers": "AI-Reviewed-by", "reviewed-by": "Reviewed-by"}  # [expect] tables of names, and their key
CASE_KEYS = {"description", "contract", "land", "root", "step", "expect"}
STEP_KEYS = {"write", "delete", "move", "binary", "symlink", "branch", "switch", "commit", "sync", "land_pr", "label",
             "preview", "merge_preview", "expect", "lint", "protection"}
LAND_PR_KEYS = {"branch", "message"}
# section 8 of the contract: the variables aisignoff reads, which no case sets (AISIGNOFF_NO_CACHE is set by the
# runner itself, per run)
CLEARED = ("GITHUB_ACTIONS", "GITHUB_REF", "GITHUB_SHA", "GITHUB_EVENT_PATH", "GITHUB_REPOSITORY",
           "GITHUB_SERVER_URL", "GIT_HOST", "GH_TOKEN", "GITHUB_TOKEN", "AISIGNOFF_EFFORT", "CLAUDE_EFFORT",
           "AISIGNOFF_NO_CACHE")


def check_case(spec: dict, name: str) -> list[str]:
    """What the runner can't read in a case: a key it doesn't know, and an expectation it would ignore."""
    out = [f"{name}: unknown key {k!r} (the runner knows {', '.join(sorted(CASE_KEYS))})"
           for k in sorted(set(spec) - CASE_KEYS)]
    project = spec.get("root", ".")
    if not isinstance(project, str) or not project or Path(project).is_absolute() or ".." in Path(project).parts:
        out.append(f"{name}: root must name a directory in the repository")
    for n, s in enumerate(spec.get("step", []), 1):
        out += [f"{name} step {n}: unknown key {k!r} (a step has {', '.join(sorted(STEP_KEYS))})"
                for k in sorted(set(s) - STEP_KEYS)]
        out += [f"{name} step {n}: {k!r} goes with preview or merge_preview, which this step hasn't: it would be "
                "checked by nothing" for k in ("expect", "lint", "protection") if k in s and "preview" not in s
                and "merge_preview" not in s]
        if "preview" in s and "merge_preview" in s:
            out.append(f"{name} step {n}: preview and merge_preview in one step: their expect would be shared")
        if "land_pr" in s:
            out += [f"{name} step {n}: unknown key {k!r} in land_pr (it has {', '.join(sorted(LAND_PR_KEYS))})"
                    for k in sorted(set(s["land_pr"]) - LAND_PR_KEYS)]
    return out


def cases() -> list[Path]:
    return sorted(CASES.glob("*.toml"))


def variants(case: Path) -> list[str]:
    return tomllib.loads(case.read_text(encoding="utf-8")).get("land", ["merge"])


# The process that commands are forked from: one request per line, answered with the exit code once the command ended.
# A child leaves the loop with the exit of "python -m aisignoff", as an interpreter of its own would.
FORK = """
import contextlib, io, json, os, runpy, sys
with contextlib.suppress(SystemExit), contextlib.redirect_stdout(io.StringIO()):
    sys.argv[1:] = ["--version"]
    runpy.run_module("aisignoff", run_name="__main__", alter_sys=True)
answers = os.dup(1)
for line in sys.stdin:
    request = json.loads(line)
    pid = os.fork()
    if not pid:
        os.close(answers)
        for fd, path, flags in ((0, os.devnull, os.O_RDONLY), (1, request["out"], os.O_WRONLY | os.O_CREAT),
                                (2, request["err"], os.O_WRONLY | os.O_CREAT)):
            opened = os.open(path, flags | (os.O_TRUNC if fd else 0), 0o600)
            os.dup2(opened, fd)
            os.close(opened)
        os.chdir(request["cwd"])
        os.environ.clear()
        os.environ.update(request["env"])
        sys.argv[1:] = request["args"]
        runpy.run_module("aisignoff", run_name="__main__", alter_sys=True)
        sys.exit()
    os.write(answers, b"%d\\n" % os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
"""


class Commands:
    """Runs aisignoff commands, each in a process of its own."""

    def __init__(self):
        self.process = self.files = None

    def start(self) -> None:
        self.files = tempfile.TemporaryDirectory(prefix="aisignoff-corpus-")
        self.process = subprocess.Popen([sys.executable, "-c", FORK], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        text=True)
        atexit.register(self.stop)

    def stop(self) -> None:
        self.process.stdin.close()
        self.process.wait()
        self.process.stdout.close()
        self.files.cleanup()

    def run(self, args: list[str], env: dict) -> tuple[int, str]:
        """The exit code of aisignoff ARGS, and what it wrote to its standard output and then to its standard error."""
        if not hasattr(os, "fork"):
            r = subprocess.run([sys.executable, "-m", "aisignoff", *args], capture_output=True, text=True, env=env)
            return r.returncode, r.stdout + r.stderr
        if self.process is None:
            self.start()
        out, err = (Path(self.files.name) / name for name in ("out", "err"))
        request = {"args": args, "env": env, "cwd": os.getcwd(), "out": str(out), "err": str(err)}
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()
        answer = self.process.stdout.readline()
        if not answer:
            raise AssertionError(f"the process that runs aisignoff ended: {self.process.wait()}")
        return int(answer), out.read_text() + err.read_text()


COMMANDS = Commands()


class Built:
    """One case built into a repository."""

    def __init__(self, root: Path, land: str, project: str = "."):
        self.root, self.land, self.labels, self.tick = root, land, {}, 0
        self.project = root / project
        self.project.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")

    def env(self) -> dict:
        self.tick += 1
        date = f"2026-01-01T00:{self.tick // 60:02d}:{self.tick % 60:02d}Z"
        return {**os.environ, "GIT_AUTHOR_NAME": "Jane", "GIT_AUTHOR_EMAIL": "jane@example.org",
                "GIT_COMMITTER_NAME": "Jane", "GIT_COMMITTER_EMAIL": "jane@example.org",
                "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date, "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1"}

    def git(self, *args: str) -> str:
        r = subprocess.run(["git", "-C", str(self.root), "-c", "commit.gpgsign=false", *args], capture_output=True,
                           text=True, env=self.env())
        if r.returncode:
            raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
        return r.stdout.strip()

    def sub(self, text: str) -> str:
        """{label}: the full hash of a labelled commit; {blob:label:path}: the blob of a file at a labelled commit (or
        HEAD); {blob:path}: the blob of a file as the work tree has it now (a file the same step writes before)."""
        def blob(m):
            rev = self.labels.get(m.group(1), m.group(1))
            return self.git("rev-parse", f"{rev}:{m.group(2)}")
        text = re.sub(r"\{blob:([A-Za-z0-9_-]+):([^}]+)\}", blob, text)
        text = re.sub(r"\{blob:([^}:]+)\}", lambda m: self.git("hash-object", "--", m.group(1)), text)
        return re.sub(r"\{([A-Za-z0-9_-]+)\}", lambda m: self.labels.get(m.group(1), m.group(0)), text)

    def cli(self, *args: str, cache: bool = False) -> tuple[int, str]:
        env = {k: v for k, v in os.environ.items() if k not in CLEARED}
        if not cache:
            env["AISIGNOFF_NO_CACHE"] = "1"
        return COMMANDS.run(["--root", str(self.project), *args], env)

    def step(self, s: dict, problems: list, where: str) -> None:
        for path, lines in s.get("write", {}).items():
            p = self.root / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("".join(self.sub(line) + "\n" for line in lines), encoding="utf-8")
        for path, target in s.get("symlink", {}).items():
            p = self.root / path
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.is_symlink() or p.exists():
                p.unlink()
            p.symlink_to(target)
        for path, hexdata in s.get("binary", {}).items():
            p = self.root / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(bytes.fromhex(hexdata))
        for path in s.get("delete", []):
            self.git("rm", "-q", "-r", "--", path)
        for old, new in s.get("move", {}).items():
            (self.root / new).parent.mkdir(parents=True, exist_ok=True)
            self.git("mv", "--", old, new)
        if "branch" in s:
            self.git("switch", "-q", "-c", s["branch"])
        if "switch" in s:
            self.git("switch", "-q", s["switch"])
        if "commit" in s:
            self.git("add", "-A")
            self.git("commit", "-q", "--allow-empty", "-m", self.sub(s["commit"]))
        if "sync" in s:  # a merge of another branch into this one, always a merge commit (git pull, a sync)
            self.git("merge", "-q", "--no-ff", "-m", f"Merge {s['sync']}", s["sync"])
        if "land_pr" in s:
            pr = s["land_pr"]
            message = self.sub(pr["message"])
            if self.land == "squash":
                self.git("merge", "-q", "--squash", pr["branch"])
                self.git("commit", "-q", "--allow-empty", "-m", message)
            else:
                self.git("merge", "-q", "--no-ff", "-m", message, pr["branch"])
        if "label" in s:
            self.labels[s["label"]] = self.git("rev-parse", "HEAD")
        if "commit" in s or "land_pr" in s or "sync" in s:
            self.cli("report", "--json", cache=True)  # the cache, carried forward from commit to commit
        if "preview" in s:
            self.check_pr(s["preview"], s, problems, f"{where} (preview)")
        if "merge_preview" in s:
            # Build the preview and identify its two expected parents independently.
            branch = self.git("symbolic-ref", "--short", "HEAD")
            topic = self.git("rev-parse", "HEAD")
            self.git("switch", "-q", "--detach", "main")
            self.git("merge", "-q", "--no-ff", "-m", f"Merge {branch} into main", branch)
            self.check_pr(s["merge_preview"], s, problems, f"{where} (merge preview)", topic)
            self.git("switch", "-q", branch)

    def check_pr(self, text: str, s: dict, problems: list, where: str, preview_of: str | None = None) -> None:
        """The check before the merge of HEAD, or of the topic PREVIEW_OF that HEAD is a merge preview of."""
        description = self.root.parent / f"description-{self.tick}.md"
        description.write_text(self.sub(text), encoding="utf-8")
        topic = ("--topic", preview_of, "--preview-topic", preview_of) if preview_of else \
            ("--topic", self.git("rev-parse", "HEAD"))
        code, out = self.cli("check-pr", "--base", "main", *topic, "--author", "Jane",
                             "--declare-from", str(description))
        result = json.loads(out)
        expect = s.get("expect", {})
        candidate = result["candidate"]
        if not code == candidate["status"] == expect.get("lint", s.get("lint", 0)):
            problems.append(f"{where}: check-pr exited {code}, expected {expect.get('lint', s.get('lint', 0))}:\n"
                            f"{candidate['output']}")
        if "protection" in s and result["protection"]["status"] != s["protection"]:
            problems.append(f"{where}: protection: expected {s['protection']}, got {result['protection']}")
        self.differ(expect, candidate.get("report", {"files": []}), problems, where)

    def report(self, cache: bool = False) -> dict:
        code, out = self.cli("report", "--json", cache=cache)
        if code:
            raise AssertionError(f"report --json exited {code}: {out}")
        return json.loads(out)

    @staticmethod
    def lines(data: dict, key: str | None = None) -> dict:
        """path -> each line's levels (or the names of KEY), from the "files" of report --json or of check-pr."""
        files = {}
        for f in data["files"]:
            parts = f.get("parts")
            def show(x):
                return "; ".join(x[key]) if key else " ".join(x[k] or "--" for k in AXES)
            if parts is None:
                files[f["path"]] = [show(f)]
                continue
            levels = [""] * sum(p["lines"] for p in parts)
            for p in parts:
                for a, b in p["runs"]:
                    levels[a - 1:b] = [show(p)] * (b - a + 1)
            files[f["path"]] = levels
        return files

    def differ(self, expect: dict, data: dict, problems: list, at: str) -> None:
        """What differs between the levels, names and mode a case expects and DATA."""
        files = self.lines(data)
        for path, want in expect.items():
            if path in ("lint", "mode", *NAMES):
                continue
            if files.get(path) != want:
                problems.append(f"{at}: {path}: expected {want}, got {files.get(path)}")
        for table, key in NAMES.items():
            if table not in expect:
                continue
            names = self.lines(data, key)
            for path, want in expect[table].items():
                if names.get(path) != want:
                    problems.append(f"{at}: {path} {table}: expected {want}, got {names.get(path)}")
        if "mode" in expect and data.get("mode") != expect["mode"]:
            problems.append(f"{at}: mode: expected {expect['mode']}, got {data.get('mode')}")

    def compare(self, expect: dict, problems: list, where: str) -> None:
        """Every expectation, without the blame cache and with the one carried forward from commit to commit."""
        levels = []
        for cache in (False, True):
            at = f"{where}{' (cache)' if cache else ''}"
            data = self.report(cache=cache)
            levels.append(self.lines(data))
            self.differ(expect, data, problems, at)
            code, out = self.cli("lint", cache=cache)
            if code != expect.get("lint", 0):
                problems.append(f"{at}: lint exited {code}, expected {expect.get('lint', 0)}:\n{out}")
        # every file, not only those the case lists: the same with the blame cache as without (contract 2.4 and 7)
        plain, cached = levels
        if cached != plain:
            problems.append(f"{where}: the blame cache changed the result: {plain} vs {cached}")


def run(case: Path, root: Path, land: str) -> list[str]:
    """Build CASE in ROOT (landing its pull requests by LAND) and return what differs from its expectations."""
    spec = tomllib.loads(case.read_text(encoding="utf-8"))
    problems = check_case(spec, case.stem)
    if problems:
        return problems
    built = Built(root, land, spec.get("root", "."))
    for n, s in enumerate(spec.get("step", []), 1):
        built.step(s, problems, f"{case.stem} [{land}] step {n}")
    built.compare(spec.get("expect", {}), problems, f"{case.stem} [{land}]")
    return problems
