"""The review folder as committed, and the recording dates carried through its exact moves."""
from __future__ import annotations

import io
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .config import FILENAME, REVIEW_DIR, ROOT_FOLDER, folder_name
from .history import Change, HistoryError, _git, _git_bytes, change_log

_RAW = ("--raw", "--no-renames", "--no-abbrev", "-z", "--relative")


def in_folder(path: str, folder: str) -> bool:
    return bool(folder) and path.startswith(folder + "/")


def is_record(path: str, folder: str) -> bool:
    return in_folder(path, folder) and path.endswith(".toml") and "/" not in path[len(folder) + 1:]


def tree_paths(root: Path, rev: str, folder: str) -> set[str]:
    if not folder:
        return set()
    return set((_git(root, "ls-tree", "-r", "--name-only", "-z", rev, "--", folder) or "").split("\0")) - {""}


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
    if blob:
        text = _git(root, "cat-file", "blob", blob)
    else:
        # A missing entry is different from failing to read an existing blob.
        entry = _git(root, "ls-tree", "-z", rev, "--", FILENAME)
        text = _git(root, "show", f"{rev}:./{FILENAME}") if entry else None
    return _parse_folder(text, rev)


def boundary_folder(root: Path, rev: str) -> str:
    """The active folder at a replay boundary."""
    return folder_at(root, rev)


def _parse_folder(text: str | None, rev: str) -> str:
    if text is None:
        return ""
    try:
        text.encode("utf-8")  # _git preserves arbitrary bytes for paths, but TOML must be UTF-8
        data = tomllib.loads(text.removeprefix("\ufeff"))
    except (UnicodeEncodeError, tomllib.TOMLDecodeError) as e:
        raise HistoryError(f"{FILENAME} of commit {rev} can't be read ({e}), so where its review folder was can't be "
                           "told: run aisignoff under a Python that reads its TOML, or choose a later readable "
                           "ai-reviews-since cutoff (which resets earlier AI reviews) (contract 4.2.8)") from e
    history = data.get("history")
    if not isinstance(history, dict) or history.get("enabled", True) is not True:
        return ""
    review = data.get("review", {})
    folder = review.get("dir", REVIEW_DIR) if isinstance(review, dict) else REVIEW_DIR
    if not isinstance(folder, str):
        return ""
    if "\0" in folder:
        raise HistoryError(f"{FILENAME} of commit {rev}: [review] 'dir' = {folder!r} holds a NUL character, which no "
                           "folder's name has. What has landed stays: choose a later readable ai-reviews-since cutoff "
                           "(which resets earlier AI reviews) (contract 4.2.8)")
    if folder and not folder_name(folder):
        # an earlier release read "./././" as no folder: guessing that again would drop reviews without a word
        raise HistoryError(f"{FILENAME} of commit {rev}: [review] 'dir' = {folder!r} {ROOT_FOLDER}. What has landed "
                           "stays: choose a later readable ai-reviews-since cutoff (which resets earlier AI reviews) "
                           "(contract 4.4.1)")
    return folder_name(folder)


def _config_texts(root: Path, blobs: list[str]) -> dict[str, str]:
    """Read the historical configuration blobs in one Git call."""
    if not blobs:
        return {}
    data = _git_bytes(root, "cat-file", "--batch", stdin=("\n".join(blobs) + "\n").encode("ascii"))
    if data is None:
        return {}
    texts = {}
    with io.BytesIO(data) as stream:
        for blob in blobs:
            header = stream.readline().split()
            if len(header) != 3:  # no body for a missing object
                continue
            body = stream.read(int(header[2]))
            stream.read(1)  # newline after the body
            if header[1] == b"blob":
                texts[blob] = body.decode("utf-8", "surrogateescape")
    return texts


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
    raw = _git(root, "log", "--first-parent", "--diff-merges=first-parent", "--format=%x1e%H", *_RAW, span, "--") or ""
    steps = change_log(raw)
    blobs = list(dict.fromkeys(change.after[1] for _, changes in steps for change in changes
                               if change.paths == [FILENAME] and change.after is not None))
    texts = _config_texts(root, blobs)
    folders: dict[str, str] = {}
    folder = None if after else ""
    for sha, changes in reversed(steps):
        parent = sha + "^1"
        if folder is None:
            folder = boundary_folder(root, parent)
        old = folder
        for change in changes:
            if change.paths == [FILENAME]:
                if change.status == "D":
                    folder = ""
                else:
                    blob = change.after[1]
                    if blob not in folders:
                        # Keep the ordinary Git error and its recording order for unreadable objects.
                        folders[blob] = (_parse_folder(texts.pop(blob), sha) if blob in texts
                                         else folder_at(root, sha, blob=blob))
                    folder = folders[blob]
                break
        moves = exact_moves(root, parent, old, folder, changes)
        yield ReviewStep(sha, old, folder, changes, moves)


def branch_folder_moves(root: Path, base: str, tip: str, old: str, new: str,
                        changes: list[Change]) -> dict[str, str]:
    """The endpoint pairs that also moved in a single commit on the branch."""
    pairs = exact_moves(root, base, old, new, changes)
    if not pairs:
        return {}
    # The folder is one transition. Pairwise matches spread across commits can each look
    # exact while a revert or modification changes the history between them.
    endpoint = {c.paths[0]: c.before for c in changes if c.status == "D"}
    for step in review_steps(root, tip, base):
        removed = {c.paths[0]: c.before for c in step.changes if c.status == "D"}
        if all(step.moves.get(path) == target and removed.get(path) == endpoint.get(path)
               for path, target in pairs.items()):
            return pairs
    return {}
