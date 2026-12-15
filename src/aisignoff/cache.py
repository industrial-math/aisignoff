"""The blame cache: what 'git blame' found for the files of the default branch at one of its
commits, kept in the repository's git folder (.git/aisignoff/) so that the next run only blames
the commits since.

It holds facts about git history only, never levels: for each line of a file, the commit blame
gives it and the line's number and path there for the commits that landed the lines
(--first-parent). These follow from the
history and the blame options alone, so the cache can't be wrong for another SIGNOFF.toml or
review; a run with other blame options (whitespace, an ignore-revs file) doesn't use it. Deleting
it only makes the next run slower. AISIGNOFF_NO_CACHE=1 turns it off.
"""
from __future__ import annotations

import gzip
import zlib
import hashlib
import json
import os
import subprocess
import tempfile
import threading
from pathlib import Path

FORMAT = 7  # only first-parent blame rows
KEEP = 3  # cache files kept, the newest first: one per commit of the default branch
PREFIX = "blame-"
SUFFIX = ".json.gz"

Row = tuple  # (commit, its line number there, whether blame stopped there, the path there)


def enabled() -> bool:
    return os.environ.get("AISIGNOFF_NO_CACHE", "").strip().lower() in ("", "0", "false", "no")


def _folder(root: Path) -> Path | None:
    """.git/aisignoff of the repository (the common one of all its worktrees)."""
    from .history import git_env
    try:
        # bytes, decoded as the file system names them: a folder name that isn't ASCII ("café") must not depend on
        # the locale (under LC_ALL=C, text=True would fail), and the same git environment as the history readers
        out = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, env=git_env())
    except (FileNotFoundError, OSError):
        return None
    folder = os.fsdecode(out.stdout).rstrip("\n") if out.returncode == 0 else ""
    if not folder:
        return None
    return Path(folder) / "aisignoff"


def _encode(rows: list[Row], shas: dict[str, int], names: dict[str, int]) -> list[list[int]]:
    """Runs of rows: [lines, commit, first line there, path, stopped], a run going on while the
    commit, path and stop stay and the line there goes up by one."""
    runs: list[list[int]] = []
    for sha, line, stopped, name in rows:
        s, p, b = shas.setdefault(sha, len(shas)), names.setdefault(name, len(names)), int(stopped)
        last = runs[-1] if runs else None
        if last and last[1] == s and last[3] == p and last[4] == b and last[2] + last[0] == line:
            last[0] += 1
        else:
            runs.append([1, s, line, p, b])
    return runs


def _decode(runs: list, shas: list[str], names: list[str]) -> list[Row]:
    """The rows of runs; ValueError for anything that isn't a run of this cache (a damaged or foreign file)."""
    rows: list[Row] = []
    for run in runs:
        if not isinstance(run, list) or len(run) != 5 or not all(type(x) is int and x >= 0 for x in run):
            raise ValueError("not a run")
        count, s, start, p, b = run
        if count < 1 or start < 1 or b > 1 or s >= len(shas) or p >= len(names):
            raise ValueError("not a run")
        rows += [(shas[s], start + k, bool(b), names[p]) for k in range(count)]
    return rows


def _digest(data: dict) -> str:
    """A check of a cache file's content (its shas, names and runs), written with it and compared on reading."""
    body = json.dumps([data.get("commit"), data.get("shas"), data.get("names"), data.get("files")],
                      separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


class BlameCache:
    """The cache of one repository. open() starts a run's use of it."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def open(self, history) -> "CacheRun | None":
        if not enabled():
            return None
        folder = _folder(self.root)
        if folder is None:
            return None
        # git's version too: another git's line diff may place a line elsewhere, so its blames aren't mixed in
        # and aisignoff's: a fix of how lines are blamed must never meet the blames of the release before it
        from . import __version__
        from .history import git_version
        key = hashlib.sha256(json.dumps([FORMAT, __version__, history.blame_options, git_version()]).encode()
                             ).hexdigest()[:16]
        return CacheRun(folder, key, history.base, history.order)


class CacheRun:
    """One run's view of the cache: the newest cached commit of the default branch's first-parent
    history (start), and the blames this run adds, saved for the default branch's commit at the end."""

    def __init__(self, folder: Path, key: str, base: str, order: dict[str, int]):
        self.folder, self.key, self.base = folder, key, base
        self.start: str | None = None
        self._data: dict = {}  # of the start commit, as read
        self._rows: dict[str, list[Row] | None] = {}  # decoded when needed
        self._new: dict[str, list[Row]] = {}  # this run's blames at base
        self._lock = threading.Lock()
        found = []
        for f in folder.glob(f"{PREFIX}*{SUFFIX}") if folder.is_dir() else ():
            sha = f.name[len(PREFIX):-len(SUFFIX)]
            if sha in order:
                found.append((order[sha], sha, f))
        for _, sha, f in sorted(found, reverse=True):
            data = self._read(f)
            if data is not None and data.get("key") == key and data.get("commit") == sha:
                self.start, self._data = sha, data
                break

    @staticmethod
    def _read(f: Path) -> dict | None:
        try:
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError, EOFError, zlib.error):  # a damaged file is no cache: blamed anew
            return None
        if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("files"), dict) \
                or not isinstance(data.get("shas"), list) or not isinstance(data.get("names"), list):
            return None
        if data.get("digest") != _digest(data):
            return None  # changed since it was written: no cache, blamed anew
        if not all(isinstance(s, str) and len(s) in (40, 64) and all(c in "0123456789abcdef" for c in s)
                   for s in data["shas"]) or not all(isinstance(n, str) for n in data["names"]):
            return None
        return data

    def rows(self, commit: str, path: str) -> list[Row] | None:
        """Cached first-parent rows at the start commit, or rows this run found at the base."""
        if commit == self.base and path in self._new:
            return self._new[path]
        if commit != self.start:
            return None
        with self._lock:
            if path not in self._rows:
                runs = self._data["files"].get(path)
                try:
                    self._rows[path] = _decode(runs, self._data["shas"], self._data["names"]) if runs is not None else None
                except (TypeError, ValueError, IndexError):
                    self._rows[path] = None
            return self._rows[path]

    def record(self, path: str, rows: list[Row]) -> None:
        with self._lock:
            self._new[path] = rows

    def save(self) -> None:
        """Write the cache for the default branch's commit: this run's blames, and those of the
        cached commit if it is the same one. Never fails a run: a cache that can't be written is
        left out."""
        if not self._new:
            return
        entries: dict[str, list[Row]] = {}
        if self.start == self.base:
            for path in self._data["files"]:
                rows = self.rows(self.base, path)
                if rows is not None:
                    entries[path] = rows
        entries.update(self._new)
        shas: dict[str, int] = {}
        names: dict[str, int] = {}
        files = {path: _encode(rows, shas, names) for path, rows in sorted(entries.items())}
        data = {"format": FORMAT, "key": self.key, "commit": self.base, "shas": list(shas), "names": list(names),
                "files": files}
        data["digest"] = _digest(data)
        tmp = None
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.folder, prefix=".tmp-", suffix=SUFFIX)
            with os.fdopen(fd, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=6, mtime=0) as fh:
                fh.write(json.dumps(data, separators=(",", ":")).encode("utf-8"))
            os.replace(tmp, self.folder / f"{PREFIX}{self.base}{SUFFIX}")
            old = sorted(self.folder.glob(f"{PREFIX}*{SUFFIX}"), key=lambda f: f.stat().st_mtime, reverse=True)
            for f in old[KEEP:]:
                f.unlink(missing_ok=True)
        except OSError:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
