"""The review folder as committed, and the recording dates carried through its exact moves."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from .config import FILENAME, REVIEW_DIR
from .history import Change, HistoryError, _git, change_log

_RAW = ("--raw", "--no-renames", "--no-abbrev", "-z", "--relative")


def in_folder(path: str, folder: str) -> bool:
    return bool(folder) and path.startswith(folder + "/")


def is_record(path: str, folder: str) -> bool:
    return in_folder(path, folder) and path.endswith(".toml") and "/" not in path[len(folder) + 1:]


def tree_paths(root: Path, rev: str, folder: str) -> set[str]:
    if not folder:
        return set()
    return set((_git(root, "ls-tree", "-r", "--name-only", "-z", rev, "--", folder, check=False) or "").split("\0")) - {""}


def overlapping(old: str, new: str) -> bool:
    return bool(old and new) and (old == new or in_folder(old, new) or in_folder(new, old))


def exact_moves(root: Path, parent: str, old: str, new: str, changes: list[Change]) -> dict[str, str]:
    """Source -> destination. Git's raw mode and object ID identify the type, mode and bytes."""
    if not old or not new or overlapping(old, new):
        return {}
    added = {c.paths[0]: c.after for c in changes if c.status == "A" and in_folder(c.paths[0], new)}
    removed = {c.paths[0]: c.before for c in changes if c.status == "D" and in_folder(c.paths[0], old)}
    if not added or not removed or tree_paths(root, parent, new):
        return {}
    moves = {}
    for path, entry in removed.items():
        target = new + path[len(old):]
        if target in added and entry == added[target]:
            moves[path] = target
    return moves


def changes_between(root: Path, base: str, tip: str) -> list[Change]:
    raw = _git(root, "diff", *_RAW, base, tip, "--") or ""
    return change_log("\x1e\0" + raw)[0][1]


def folder_at(root: Path, rev: str, *, blob: str | None = None) -> str:
    """Read only the historical settings that determine whether and where a record is read."""
    text = (_git(root, "cat-file", "blob", blob) if blob else
            _git(root, "show", f"{rev}:./{FILENAME}", check=False))
    if text is None:
        return ""
    try:
        data = tomllib.loads(text.removeprefix("\ufeff"))
    except tomllib.TOMLDecodeError as e:
        raise HistoryError(f"{FILENAME} of commit {rev} can't be read ({e}), so where its review folder was can't be "
                           "told: run aisignoff under a Python that reads its TOML (contract 4.2.8)") from e
    history = data.get("history")
    if not isinstance(history, dict) or history.get("enabled", True) is not True:
        return ""
    review = data.get("review", {})
    folder = review.get("dir", REVIEW_DIR) if isinstance(review, dict) else REVIEW_DIR
    return "/".join(p for p in folder.split("/") if p not in ("", ".")) if isinstance(folder, str) else ""


@dataclass
class ReviewStep:
    sha: str
    old: str
    folder: str
    changes: list[Change]
    moves: dict[str, str]


def review_steps(root: Path, rev: str, after: str | None = None):
    """First-parent review-folder transitions, oldest first, with literal tree changes."""
    span = f"{after}..{rev}" if after else rev
    raw = _git(root, "log", "--first-parent", "--diff-merges=first-parent", "--format=%x1e%H", *_RAW, span) or ""
    folder = None if after else ""
    for sha, changes in reversed(change_log(raw)):
        parent = sha + "^1"
        if folder is None:
            folder = folder_at(root, parent)
        old = folder
        for change in changes:
            if change.paths == [FILENAME]:
                folder = "" if change.status == "D" else folder_at(root, sha, blob=change.after[1])
                break
        moves = exact_moves(root, parent, old, folder, changes)
        yield ReviewStep(sha, old, folder, changes, moves)


def branch_folder_moves(root: Path, base: str, tip: str, old: str, new: str,
                        changes: list[Change]) -> dict[str, str]:
    """The endpoint pairs that also moved in a single commit on the branch."""
    pairs = exact_moves(root, base, old, new, changes)
    if not pairs:
        return {}
    committed = {pair for step in review_steps(root, tip, base) for pair in step.moves.items()}
    return {path: target for path, target in pairs.items() if (path, target) in committed}
