"""The declarations of the changes that landed: one per commit of the default branch's first-parent history
(a merged pull request's merge or squash commit), read from its message as the check before the merge reads
a pull request description. `aisignoff badge --commits` counts them, for repositories that declare changes
but not files (no SIGNOFF.toml needed).

Where the repository has a SIGNOFF.toml, its [[commits]] corrections count. A message declares generation and human
review only: a change's AI review is that of the record files the commit added to the review folder with commit =
"self" (the review of the change, added to it before the merge): the lowest over the files in which it lands lines
of their reviews, a file without one A0 (0.46.0). Commits are
counted by the hard rules only, as lint reads history: an axis with conflicting levels in one message, or a level that
isn't one ("g3"), is unknown. Whether a reviewer is a self-check or the model that wrote the change is judged before
the merge, never here."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from .config import FILENAME, Config, config_path, parse, read_toml
from .history import (History, HistoryError, _git, _git_bytes, commit_of_hash, default_tip, combine, _records,
                      check_git, check_hash_widths, hash_width, log_changes, parse_landed, Piece, read_stored_record,
                      pieces_from_values, short, with_owner_ai, ignored_revs)
from .model import AI, GENERATION, HUMAN, LEVEL_KEYS, error_axes, validate

UNKNOWN = "unknown"



@dataclass
class Changes:
    """How many of the commits declare which level, per axis."""

    commits: int = 0
    generation: Counter = field(default_factory=Counter)
    human: Counter = field(default_factory=Counter)
    ai: Counter = field(default_factory=Counter)
    boxes: int = 0  # declared with the ticked boxes of the pull request template
    corrected: int = 0  # with a [[commits]] entry of SIGNOFF.toml
    conflicting: int = 0  # an axis with conflicting levels, counted as unknown
    incomplete: int = 0  # an axis that breaks a hard rule (H1 without Reviewed-by, ...), counted as unknown
    problems: list[str] = field(default_factory=list)

    @property
    def declared(self) -> int:
        return sum(self.generation.values())

    @property
    def trailers(self) -> int:
        return self.declared - self.boxes


def _level(piece, levels: dict) -> str:
    """A piece's level as counted: unknown where it is missing or not a level."""
    if piece is None or piece.level is None:
        return UNKNOWN
    level = str(piece.level)  # as lint reads it: "g3" is no level
    return level if level in levels else UNKNOWN


def _corrections(root: Path, config) -> dict[str, dict]:
    """Commit -> the axes its [[commits]] entries of SIGNOFF.toml correct (entries that name no commit of
    this repository are lint's to report)."""
    out: dict[str, dict] = {}
    for entry in config.commits:
        sha = commit_of_hash(root, entry.commit) or ""
        if sha:
            out.setdefault(sha, {}).update(
                pieces_from_values(entry.values, f"{entry.filename} [[commits]] {short(sha)}", "commit"))
    return out


def _check_settings(root: Path, config) -> None:
    """The [history] settings that name something must name something that exists, as for every other command
    (exit code 2): a count of the commits isn't made on a configuration that is wrong. The default branch as lint
    finds it (history.default_tip)."""
    h = config.history
    if not h.enabled:
        return
    tip = default_tip(root, h.default_branch)
    if h.default_branch and tip is None:
        raise HistoryError(f"[history] default-branch: there is no branch {h.default_branch} here (neither "
                           f"origin/{h.default_branch} nor {h.default_branch})")
    if h.ignore_revs_file and (root / h.ignore_revs_file).is_symlink():
        raise HistoryError(f"{h.ignore_revs_file} is a symbolic link: the blame ignore file must be a regular file of "
                           "the project")
    if h.ignore_revs_file and not (root / h.ignore_revs_file).is_file():
        raise HistoryError(f"[history] ignore-revs-file: {h.ignore_revs_file} does not exist")
    for key, rev in (("require-trailers-since", h.require_trailers_since), ("ai-reviews-since", h.ai_reviews_since)):
        if not rev:
            continue
        since = commit_of_hash(root, rev) or ""
        tip = tip or (_git(root, "rev-parse", "--verify", "--quiet", "HEAD", check=False) or "").strip()
        chain = (_git(root, "rev-list", "--first-parent", tip, "--", check=False) or "").split() if tip else []
        if not since or since not in chain:
            raise HistoryError(f"[history] {key}: {rev} is not a commit of the default branch")

def _static_landed_files(root: Path, sha: str, config) -> set[str]:
    """The files in which commit SHA lands lines against its first parent (a file with an added line, or a binary
    one), outside the review folder, SIGNOFF.toml and the files excluded: the files whose lines its review would
    cover. With ignore-whitespace, a file whose only change is whitespace lands none, as git blame -w reads it."""
    space = ["-w"] if config.history.enabled and config.history.ignore_whitespace else []
    out = _git(root, "diff-tree", "-r", "--root", "--no-commit-id", "--numstat", "-z", "--no-renames", "--relative",
               *space, "-m", "--first-parent", sha, check=False) or ""
    files = set()
    for row in out.split("\0"):
        added, _, rest = row.partition("\t")
        _deleted, _, name = rest.partition("\t")
        if not name or added == "0":
            continue
        folder = config.review_dir
        if (folder and name.startswith(folder + "/")) or name == FILENAME or config.is_excluded(name):
            continue
        files.add(name)
    return files


def _static_self_reviews(root: Path, rev: str, config) -> dict[str, Piece]:
    """Keep the commit counter's existing semantics for repositories without [history]."""
    from .config import SELF, ConfigError
    from .pullrequest import self_review
    folder = config.review_dir
    if not folder:
        return {}
    out = _git(root, "log", "--first-parent", "--diff-merges=first-parent", "--diff-filter=AD", "--no-renames", "--raw",
               "--no-abbrev", "-z", "--relative", "--format=%x1e%H", rev, check=False) or ""
    every: dict[str, list] = {}
    width = hash_width(root)
    for sha, changes in log_changes(out):
        gone = {old for status, old, _new, _paths in changes if status == "D"}
        for status, _old, new, paths in changes:
            name = paths[0] if paths else ""
            if status != "A" or new in gone or not name.endswith(".toml") or not name.startswith(folder + "/") \
                    or "/" in name[len(folder) + 1:]:
                continue
            try:
                entries = read_stored_record(root, _git_bytes(root, "cat-file", "blob", new) or b"", name, width)
            except ConfigError:
                continue
            every.setdefault(sha, []).extend(a for a in entries if a.commit == SELF)
    found = {}
    for sha, records in every.items():
        piece, _ = self_review(records, landing=lambda: ((p, True) for p in _static_landed_files(root, sha, config)))
        if piece is not None:
            found[sha] = piece
    return found


def _original_records(root: Path, rev: str, eligible: set[str], after: str | None = None):
    """The original self entries of eligible changes, from the folder active in each commit."""
    from .config import SELF, ConfigError
    from .review_history import is_record, review_steps
    width = hash_width(root)
    for step in review_steps(root, rev, after=after):
        if step.sha not in eligible or not step.folder:
            continue
        moved = set(step.moves.values())
        records = []
        for change in step.changes:
            name = change.paths[0]
            if (change.status != "A" or name in moved or not is_record(name, step.folder)
                    or not change.after[0].startswith("100")):
                continue
            try:
                entries = read_stored_record(root, _git_bytes(root, "cat-file", "blob", change.after[1]) or b"", name, width)
            except ConfigError:
                continue  # lint diagnoses the current records independently
            records.extend(a for a in entries if a.commit == SELF)
        if records:
            yield step.sha, (step.folder, records)


def count(root: Path, rev: str = "HEAD") -> Changes:
    """The declarations of the commits on the first-parent history of `rev`. Commits without a generation
    level (from before the policy) are not counted."""
    check_git()
    if (_git(root, "rev-parse", "--is-shallow-repository", check=False) or "").strip() == "true":
        # the counts would be of the commits at hand, not of the history
        raise HistoryError("this is a shallow clone (check out with fetch-depth: 0): the commits of the default "
                           "branch can't all be counted")
    data = read_toml(root)
    config = parse(data, config_path(root)) if data is not None else Config(path=None)
    check_hash_widths(root, config)
    _check_settings(root, config)
    out = Changes()
    corrections = _corrections(root, config)
    log = _git(root, "log", "--first-parent", f"--format={History.FORMAT}", rev, "--")
    since = config.history.ai_reviews_since if config.history.enabled else None
    since = commit_of_hash(root, since) if since else None
    reset = set((_git(root, "rev-list", "--first-parent", since, "--", check=False) or "").split()) if since else set()
    # read whether or not a count needs it: lint stops on an ignore file that can't be used
    ignored = ignored_revs(root, config.history.ignore_revs_file, out.problems) if config.history.enabled else []
    from .landing import historical_landing_files
    from .pullrequest import self_review

    @cache
    def options():
        return (["-w"] if config.history.ignore_whitespace else []) + ["--root"] + [
            arg for sha, _name in ignored for arg in ("--ignore-rev", sha)]

    declared = {}
    for sha, parents, _subject, author, message in _records(log or ""):
        out.commits += 1
        body = message.split("\n", 1)[1] if "\n" in message else ""
        pieces, _ = parse_landed(body, author, f"commit {short(sha)}")
        pieces = with_owner_ai({**pieces, **corrections.get(sha, {})}, f"commit {short(sha)}")
        if pieces.get(0) is not None:
            declared[sha] = (pieces, parents.split()[0] if parents else None)
    eligible = declared.keys() - reset
    # A caller may ask for a different history than the default branch. The cutoff is a replay
    # boundary only if it is actually on that history's first-parent chain.
    chain = set((_git(root, "rev-list", "--first-parent", rev, "--") or "").split()) if since else set()
    after = since if since in chain else None
    originals = (dict(_original_records(root, rev, eligible, after))
                 if config.history.enabled and eligible else {})
    static = {} if config.history.enabled else _static_self_reviews(root, rev, config)
    for sha, (pieces, parent) in declared.items():
        if sha in originals:
            folder, records = originals[sha]
            pieces[2], _ = self_review(records, pieces[2],
                                       lambda: historical_landing_files(root, config, folder, sha, parent, options))
        elif sha in static:
            pieces[2] = static[sha]
        g = _level(pieces.get(0), GENERATION)
        # a generation that is declared but isn't a level ("g3") is unknown; the other axes still count
        if sha in corrections:
            out.corrected += 1
        human, ai = pieces.get(1), pieces.get(2)
        h, a = _level(human, HUMAN), _level(ai, AI)
        # conflicting levels for one axis in one message: that axis is unknown
        conflicts = {x for p in pieces.values() if p is not None for x in p.problems}
        bad = {k for x in conflicts for k in error_axes(x)}
        if bad:
            out.conflicting += 1
            out.problems += sorted(conflicts)
            g, h, a = (UNKNOWN if key in bad else v for key, v in zip(LEVEL_KEYS, (g, h, a)))
        # the hard rules, as lint reads history: an axis whose names are missing or wrong is unknown (H3 without the
        # responsible human, G2 without Assisted-by, ); a missing axis or an invalid level is unknown
        # already, and so are the values of the policies before ("AI-Review: A-", "AI-Verification: V0-V3"), as
        # lint reads them
        hard = [e for e in validate(combine([pieces.get(i) for i in range(3)])) if not e.startswith("missing ")]
        broken = {k for e in hard for k in error_axes(e)} - bad
        if broken:
            out.incomplete += 1
            g, h, a = (UNKNOWN if key in broken else v for key, v in zip(LEVEL_KEYS, (g, h, a)))
        if "pull request checkboxes" in pieces[0].source:
            out.boxes += 1
        out.generation[g] += 1
        out.human[h] += 1
        out.ai[a] += 1
    return out


def summary_markdown(changes: Changes) -> str:
    """The job summary: how many commits are declared, and how."""
    lines = [f"### AI declarations\n\n{changes.declared} of {changes.commits} commits on the default branch are declared"]
    notes = [f"{changes.boxes} from the ticked questions of merged pull requests"] if changes.boxes else []
    if changes.trailers:
        notes.append(f"{changes.trailers} with \"Key: value\" lines")
    lines[0] += f" ({'; '.join(notes)}).\n" if notes else ".\n"
    how = []
    if changes.corrected:
        how.append(f"{changes.corrected} corrected by [[commits]] entries of SIGNOFF.toml.")
    if changes.incomplete:
        how.append(f"{changes.incomplete} with a level whose names are missing or wrong (as lint reads them), counted "
                   "as unknown on that axis.")
    if changes.conflicting:
        how.append(f"{changes.conflicting} with conflicting levels, counted as unknown on that axis.")
    if how:
        lines.append(" ".join(how) + "\n")
    lines.append("| Level | Commits |\n|---|---|")
    for counts in (changes.generation, changes.human, changes.ai):
        for k, n in sorted(counts.items()):
            lines.append(f"| {k} | {n} |")
    return "\n".join(lines) + "\n"
