"""The paths in which a change lands at least one line or unit."""
from __future__ import annotations

from .config import FILENAME
from .diff import EMPTY_BLOBS, SYMLINK_MODE, _blob_units, changed_lines
from .globbing import matches
from .history import _git, blame
from .review_history import in_folder


def landing_files(config, folder: str, changes: dict, *, paths=None, owns_line=None):
    """The landing population, with False for an override (which always contributes A0).

    CHANGES pairs surviving paths with the old path and the removed and added lines or units from
    the line diff. PATHS limits a preview to visible files. For a landed snapshot, OWNS_LINE can
    resolve attribution that a diff alone cannot tell, such as a commit in the ignore-revs file.
    """
    for path, (old, _removed, added) in changes.items():
        if path == FILENAME or in_folder(path, folder) or any(matches(p, path) for p in config.exclude):
            continue
        if paths is not None and path not in paths:
            continue
        if (old is None or added) and (owns_line is None or owns_line(path)):
            annotation = config.match(path)
            yield path, annotation is None or annotation.precedence != "override"


def historical_landing_files(root, config, folder, sha, parent, options):
    """The same population at a first-parent commit, with today's attribution and scope rules."""
    if parent is None:
        parent = (_git(root, "hash-object", "-t", "tree", "--stdin", stdin=b"") or "").strip()
    diff = changed_lines(root, parent, config.history.ignore_whitespace, tip=sha)
    changes = {new: (old, removed, added) for (old, new), (removed, added) in diff.items() if new}

    def owns_line(path):
        row = _git(root, "ls-tree", "-z", sha, "--", path) or ""
        mode, _, blob = row.partition("\t")[0].split()
        if mode == "160000":
            return False  # a submodule isn't a file of the project
        if mode == SYMLINK_MODE or blob in EMPTY_BLOBS or _blob_units(root, [blob])[blob][1]:
            return True
        return any(owner == sha for owner, _, _, _ in blame(root, sha, path, True, None, options()))

    return landing_files(config, folder, changes, owns_line=owns_line)
