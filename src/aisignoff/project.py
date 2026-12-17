"""Finding the files of a project and resolving each file's declaration."""
from __future__ import annotations

import os
import stat
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .config import FILENAME, Config, load
from .history import BINARY_PROBE, fs_name, git_name
from .model import Declaration, axis_level, printable, validate

ALWAYS_SKIPPED = {FILENAME}


class ProjectError(Exception):
    pass


def _inside_git(root: Path) -> bool:
    return any((p / ".git").exists() for p in (root, *root.parents))


def list_files(root: Path) -> list[str]:
    """Files of the project, relative to root with '/' separators.

    In a git work tree: tracked files plus untracked files that are not ignored
    (so .gitignore is respected). Outside git: every file below root except .git/.
    """
    if _inside_git(root):
        try:
            from .history import git_env
            # git_env: the repository's own ignore rules, not a personal excludes file (core.excludesFile of the
            # user's configuration), so that every machine checks the same files
            out = subprocess.run(
                ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                capture_output=True, check=True, env=git_env(),
            ).stdout
        except FileNotFoundError:
            raise ProjectError("this is a git repository, but git is not installed, so .gitignore "
                               "cannot be respected")
        except subprocess.CalledProcessError as e:
            message = e.stderr.decode("utf-8", "replace").strip()
            raise ProjectError(f"git ls-files failed: {message}")
        names = sorted({n for n in out.decode("utf-8", "surrogateescape").split("\0") if n})
        # a file below a symlinked folder isn't one of the repository's: git doesn't track through links
        return [n for n in names if _in_work_tree(root, n)
                and not any((root / fs_name(n)).parents[k].is_symlink() for k in range(len(Path(n).parts) - 1))]
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for f in filenames:
            # a name as git would give it, whatever the file system encoding: the same in every locale
            found.append(git_name(Path(dirpath, f).relative_to(root).as_posix()))
    return sorted(found)


def _in_work_tree(root: Path, name: str) -> bool:
    """Whether a file git lists is in the work tree as a file or a symlink. One deleted there (not staged yet) isn't,
    nor is a folder (a submodule); a file that is there but can't be looked at is an error, never left out."""
    try:
        mode = os.lstat(root / fs_name(name)).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return False  # deleted in the work tree, or a folder above it replaced by a file
    except OSError as e:
        raise ProjectError(f"{printable(name)} can't be read: {e.strerror or e}") from e
    if stat.S_ISDIR(mode):
        return False  # a submodule, or a file replaced by a folder
    if stat.S_ISREG(mode) or stat.S_ISLNK(mode):
        return True
    raise ProjectError(f"{printable(name)} is neither a file nor a symbolic link, which git can't track")


@dataclass
class FileResult:
    """The declaration of one file. With [history], also its parts: runs of lines that share one
    declaration (then 'declaration' is the part with the most lines, 'errors' those of all parts)."""

    path: str
    declaration: Declaration
    errors: list[str]
    parts: list | None = None  # list[history.Part] in history mode
    line_parts: list[int] | None = field(default=None, repr=False)  # part index of each line


def line_count(root: Path, path: str) -> int:
    """Lines of a file. Binary and empty files and symlinks count as one line (one unit, as in
    [history]); a file that is gone (deleted, not committed yet) as zero. A last line without a newline counts.
    A file that is there but can't be read is an error: its lines would be missing from every total."""
    full = root / fs_name(path)
    if full.is_symlink():
        return 1
    try:
        data = full.read_bytes()
    except FileNotFoundError:
        return 0
    except OSError as e:
        raise ProjectError(f"{path} can't be read: {e.strerror or e}") from e
    if not data or b"\x00" in data[:BINARY_PROBE]:
        return 1
    return data.count(b"\n") + (not data.endswith(b"\n"))


def weighted_parts(root: Path, result: FileResult, weight: str):
    """(declaration, errors, weight) per part of a file. Weight "lines" counts lines; "files"
    counts the file as 1, split by the line shares of its parts."""
    if result.parts is None:
        w = 1 if weight == "files" else line_count(root, result.path)
        return [(result.declaration, result.errors, w)]
    total = sum(p.lines for p in result.parts) or 1
    return [(p.declaration, p.errors, p.lines if weight == "lines" else p.lines / total) for p in result.parts]


def level_counts(root: Path, results: list[FileResult], weight: str, key: str) -> Counter:
    """Level -> the weight that has it, on one axis (FINDINGS_AXIS: the findings levels)."""
    counts = Counter()
    for r in results:
        for d, errors, w in weighted_parts(root, r, weight):
            counts[axis_level(d, errors, key)] += w
    return counts


def _history_result(path: str, parts: list) -> FileResult:
    from .history import format_runs
    main = max(parts, key=lambda p: p.lines)
    errors = []
    for p in parts:
        if p.advisory:  # not on the default branch yet, and nothing declares the change: shown, never an error
            continue
        prefix = "" if len(parts) == 1 else format_runs(p.runs) + ": "
        errors += [prefix + e for e in p.errors]
    index = [0] * sum(p.lines for p in parts)
    for i, p in enumerate(parts):
        for a, b in p.runs:
            index[a - 1:b] = [i] * (b - a + 1)
    return FileResult(path, main.declaration, errors, parts, index)


def resolve(config: Config, path: str) -> Declaration:
    """Declaration of one file: its annotation in SIGNOFF.toml. The content of a file is never read
    for a declaration."""
    annotation = config.match(path)
    return annotation.declaration() if annotation is not None else Declaration()


class Project:
    def __init__(self, root: Path, *, snapshot: bool = False):
        root = Path(root)
        if not root.is_dir():
            raise ProjectError(f"project root {root} is not a directory")
        self.root = root.resolve()
        self.snapshot = snapshot
        self.proposal_topic: str | None = None
        self.config = load(self.root, snapshot=snapshot)
        self.history_problems: list[str] = []
        self.history_warnings: list[str] = []  # lint shows them; --strict fails on them
        self.history_notes: list[str] = []  # for the reader: never a failure
        self.history = None  # the History of the last results(), when it was used
        self.history_used = False
        # HEAD is a commit of the default branch, or will be one as it is (lint --landed)
        self.landed = False
        self.use_cache = True  # the blame cache in .git/aisignoff (cache.py)

    def history_wanted(self) -> bool:
        return self.config.history.enabled

    def files(self) -> list[str]:
        if self.snapshot:
            from .history import _git
            names = [entry.partition("\t")[2] for entry in _git(self.root, "ls-tree", "-r", "-z", "HEAD").split("\0")
                     if entry.startswith(("100", "120000 "))]
        else:
            names = list_files(self.root)
        return [f for f in names if f not in ALWAYS_SKIPPED and not self.config.is_excluded(f)]

    def results(self, declared=None, base: str | None = None, quiet: bool = False, *, policy: bool = True) -> list[FileResult]:
        """Every file's declaration. With [history] enabled (and full git history at hand), line
        by line; 'declared' (a Declaration, or one history.Piece per axis) then declares the
        change that isn't on the default branch yet, which starts at 'base' if given."""
        files = self.files()
        fallback = {f: resolve(self.config, f) for f in files}

        def one(f: str) -> FileResult:
            annotation = self.config.match(f)
            if annotation is not None and annotation.precedence == "override":
                d = fallback[f]
                return FileResult(f, d, validate(d))
            return _history_result(f, history.resolve_lines(f, fallback[f]))

        with ThreadPoolExecutor(max_workers=min(8, (os.cpu_count() or 2))) as pool:
            history = self._history(declared, base, quiet, pool.map, policy=policy)
            if history is None:
                return [FileResult(f, d, validate(d)) for f, d in fallback.items()]
            if self.snapshot:
                # Resolve once on the caller's snapshot context before worker threads use it.
                history.gate_rules()
            out = list(pool.map(one, files))
        self.history_warnings = history.warnings()
        self.history_notes = list(dict.fromkeys(self.history_notes + history.history_notes()))
        if history.cache is not None:
            history.cache.save()
        return out

    def _history(self, declared, base, quiet, map_files=map, *, policy: bool = True):
        self.history_used = False
        self.history_problems = []
        self.history_warnings = []
        self.history_notes = []
        self.history = None
        if not self.history_wanted():
            return None
        from .history import History, HistoryError, pieces_from_values, unavailable_reason
        reason = unavailable_reason(self.root)
        if reason and "shallow" in reason:
            # the lines can't be worked out one by one: no command gives file-level data in their place (a CI
            # checkout without fetch-depth: 0 would publish badges and reports of the wrong levels)
            raise ProjectError(f"[history] is enabled, but this is a {reason}: the lines can't be worked out one by "
                               "one without the whole history")
        if reason:
            # a warning like the others, which lint shows and lint --strict fails on (contract 6.2); the commands that
            # don't show warnings say it on stderr
            warning = f"[history] is enabled, but this is a {reason}; using the file-level declarations"
            self.history_warnings = [warning]
            if not quiet:
                print(f"warning: {warning}", file=sys.stderr)
            settings = self.config.history
            required = ("require-trailers-since" if settings.require_trailers_since is not None
                        else 'undeclared = "error"' if settings.undeclared == "error" else None)
            if required:
                # the check that lint exists for can't run: fail instead of passing unnoticed
                self.history_problems = [f"[history] {required} is set, but this is a {reason}, "
                                         "so the commits can't be checked"]
            return None
        if isinstance(declared, Declaration):
            declared = pieces_from_values(declared.as_dict(), "declared for this change", "declared")
        try:
            from .cache import BlameCache
            history = History(self.root, self.config, declared, base, self.landed,
                              BlameCache(self.root) if self.use_cache else None, snapshot=self.snapshot,
                              proposal_topic=self.proposal_topic, map_files=map_files, policy=policy)
        except HistoryError as e:
            raise ProjectError(str(e))
        self.history_used = True
        self.history = history
        self.history_problems = history.problems
        self.history_notes = history.notes
        return history

    def unused_annotations(self, files: list[str]) -> list[int]:
        return [a.index for a in self.config.annotations if not any(a.matches(f) for f in files)]
