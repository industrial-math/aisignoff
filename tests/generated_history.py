"""Build small Git histories from deterministic, typed actions."""

from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from random import Random
import os
import subprocess
import sys


class Kind(Enum):
    ADD = auto()
    EDIT = auto()
    RENAME = auto()
    RENAME_EDIT = auto()
    COPY = auto()
    DELETE = auto()
    RESTORE = auto()
    REVERT = auto()
    BLOB_REVIEW = auto()
    COMMIT_REVIEW = auto()
    LAND_SELF_REVIEW = auto()


@dataclass(frozen=True)
class Action:
    kind: Kind
    path: str
    other: str = ""
    line: int = 0

    def __str__(self):
        out = " ".join(filter(None, (self.kind.name, self.path, self.other)))
        if self.kind in (Kind.EDIT, Kind.RENAME_EDIT, Kind.LAND_SELF_REVIEW):
            out += f" line={self.line + 1}"
        return out


DECLARATION = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane"
CONFIG = 'version = 4\n[history]\nenabled = true\ndefault-branch = "main"\n'


def actions(seed: int, index: int) -> list[Action]:
    rng = Random(f"{seed}:{index}")
    old, other, moved, spare = rng.sample(["a", "b", "c", "d"], 4)
    line = rng.randrange(8)
    extra = (
        [],
        [Action(Kind.ADD, spare), Action(Kind.EDIT, other, line=line)],
        [Action(Kind.DELETE, moved)],
        [Action(Kind.DELETE, other), Action(Kind.RESTORE, other, "initial")],
        [Action(Kind.EDIT, other, line=line), Action(Kind.REVERT, other)],
        [Action(Kind.EDIT, moved, line=line), Action(Kind.RESTORE, moved, "after-rename")],
    )[index % 6]
    rename = Kind.RENAME if index % 2 == 0 else Kind.RENAME_EDIT
    return [Action(Kind.BLOB_REVIEW, old), Action(Kind.COMMIT_REVIEW, other, "initial"),
            Action(rename, old, moved, line), Action(Kind.COPY, moved, old), *extra,
            Action(Kind.LAND_SELF_REVIEW, other, line=(line + 1) % 8)]


class HistoryBuilder:
    def __init__(self, path: Path, plan: list[Action]):
        self.path = path
        self.path.mkdir()
        self.git("init", "-qb", "main")
        (path / "SIGNOFF.toml").write_text(CONFIG, encoding="utf-8")
        for name in (plan[0].path, plan[-1].path):
            self.write(name, [f"{name} original content on line {n}" for n in range(8)])
        self.commit("initial content")
        self.git("tag", "initial")

    def git(self, *args):
        date = "2026-01-01T00:00:00Z"
        env = {**os.environ, "GIT_AUTHOR_NAME": "Jane", "GIT_AUTHOR_EMAIL": "jane@example.org",
               "GIT_COMMITTER_NAME": "Jane", "GIT_COMMITTER_EMAIL": "jane@example.org",
               "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date, "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_CONFIG_NOSYSTEM": "1"}
        return self.run(["git", "-c", "commit.gpgsign=false", *args], env)

    def cli(self, *args, cache=True):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_") and k != "AISIGNOFF_NO_CACHE"}
        if not cache:
            env["AISIGNOFF_NO_CACHE"] = "1"
        return self.run([sys.executable, "-m", "aisignoff", *args], env)

    def run(self, args, env):
        result = subprocess.run(args, cwd=self.path, env=env, capture_output=True, text=True)
        assert result.returncode == 0, f"{args}: {result.stdout}{result.stderr}"
        return result.stdout

    def write(self, path, lines):
        (self.path / path).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message, "-m", DECLARATION)

    def edit(self, path, line):
        lines = (self.path / path).read_text(encoding="utf-8").splitlines()
        lines[line] += " (changed)"
        self.write(path, lines)

    def review(self, *target, name, finding):
        self.cli("attest", *target, "-a", "A1", "--findings", finding, "--ai-reviewed-by", name,
                 "--to", f"reviews/{name}.toml", cache=False)

    def step(self, action: Action):
        kind, path, other, line = action.kind, action.path, action.other, action.line
        match kind:
            case Kind.ADD:
                self.write(path, [f"{path} new content on line {n}" for n in range(8)])
            case Kind.EDIT:
                self.edit(path, line)
            case Kind.RENAME | Kind.RENAME_EDIT:
                self.git("mv", "--", path, other)
                if kind == Kind.RENAME_EDIT:
                    self.edit(other, line)
                self.commit(str(action))
                self.git("tag", "after-rename")
                return
            case Kind.COPY:
                (self.path / other).write_bytes((self.path / path).read_bytes())
            case Kind.DELETE:
                self.git("rm", "-q", "--", path)
            case Kind.RESTORE:
                self.git("restore", f"--source={other}", "--", path)
            case Kind.REVERT:
                self.git("revert", "--no-commit", "HEAD")
            case Kind.BLOB_REVIEW:
                self.review(path, name="content", finding="major")
            case Kind.COMMIT_REVIEW:
                self.review(path, "--commit", other, name="origin", finding="minor")
            case Kind.LAND_SELF_REVIEW:
                self.git("switch", "-qc", "topic")
                self.edit(path, line)
                self.commit(str(action))
                self.review("--self", path, name="topic", finding="none")
        self.commit(str(action))

    def land(self):
        self.git("switch", "-qc", "merged", "main")
        self.git("merge", "-q", "--no-ff", "-m", "Land topic\n\n" + DECLARATION, "topic")
        self.git("switch", "-qc", "squashed", "main")
        self.git("merge", "-q", "--squash", "topic")
        self.commit("Land topic")
