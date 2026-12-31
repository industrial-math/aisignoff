"""Line-level declarations from git history (the [history] table of SIGNOFF.toml).

Each line has one owner, and the owner declares it:

1. The owner is the commit that landed the line on the default branch
   ('git blame --first-parent'): a commit made there directly, a squash commit, or the merge
   commit of a pull request. Its message declares the generation and the human review with
   "Key: value" lines (AI-Generation, Human-Review, ...) or the ticked checkboxes of a pull request
   template; a [[commits]] entry corrects it. Its AI review is A0. Commits and pull requests inside
   it declare nothing.
2. A review is the higher of the owner's level (or the file level's, where that declares the
   line) and those of the [[attestations]] entries that cover the line: a person's in SIGNOFF.toml,
   an AI review in a record file of the review folder.
3. An owner that declares nothing leaves its lines to the file-level declaration (the annotations of
   SIGNOFF.toml), or fails lint with undeclared = "error". One that declares some
   axes but not all, or leaves the template unfilled, is an error.

Lines that aren't on the default branch yet (a feature branch, a pull request's merge preview,
uncommitted changes) are the diff against it. They take the declaration given for the change
(the pull request description); without one they are shown with the generation their commits
say, and nothing about them fails. 'landed' (lint --landed, a merge queue's run) says that HEAD
is a commit of the default branch as it is.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from bisect import bisect_right
from dataclasses import dataclass, replace
from typing import NamedTuple
from pathlib import Path, PurePosixPath

from .gate import judge
from .globbing import matches
from .model import (AI_REVIEWED, AIR, ASSISTED, AXES, FINDINGS, FINDINGS_REVIEWS, GEN, LEVEL_KEYS, LIST_KEYS, REPORT,
                    Declaration, Problem, canonical_key, error_axes, findings_value, printable, reviewer_names,
                    valid_findings, validate, worst_findings)

# the scope of a record of commit = "self" that the change under check adds: the lines of the change (origin "pending")
CHANGE = "the change"
_REV_LIKE = re.compile(r"[0-9A-Za-z][0-9A-Za-z._/^~@{}-]{0,79}")  # a hash, tag or branch, as an entry names one
_FULL_HASH = re.compile(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}")  # a full object name: SHA-1, or SHA-256
REVERT = re.compile(r"^This reverts commit ([0-9a-f]{7,64})", re.M)
# GitHub's Revert button: the pull request's description, and the subject of its commits
REVERT_PR = re.compile(r"^Reverts ([\w.-]+/[\w.-]+#\d+)", re.M)
REVERT_SUBJECT = re.compile(r'^Revert "')
# the subject GitHub gives a pull request's merge commit, and (by default) its squash commit
# Fix mistakes: the merge box held an older text than the description (lint's landing_hints)
LANDED_OLDER_URL = "https://www.industrial-mathematics.org/aisignoff/fixing/#the-merge-box-held-an-older-description"
PULL_REQUEST = re.compile(r"^Merge pull request #\d+ |\(#\d+\)$")
QUEUE_REF = "refs/heads/gh-readonly-queue/"  # GITHUB_REF of a merge queue's run: HEAD is what will land
_MERGE_REF = re.compile(r"refs/pull/[0-9]+/merge")  # GITHUB_REF of a pull request's run: GITHUB_SHA is a merge preview
BINARY_PROBE = 16384


class HistoryError(Exception):
    pass


# git with the settings that change what aisignoff reads pinned to git's defaults, so that a
# personal or system config (another diff algorithm, other output formats; for an ignore-revs
# file of one's own, see _blame) can't make one machine work out other levels than another
GIT = ["git", "-c", "blame.markIgnoredLines=false", "-c", "log.showRoot=true", "-c", "advice.graftFileDeprecated=false",
       "-c", "blame.markUnblamableLines=false", "-c", "diff.algorithm=myers", "-c", "diff.renames=true",
       "-c", "diff.noprefix=false", "-c", "diff.mnemonicPrefix=false", "-c", "diff.relative=false",
       "-c", "diff.external=", "-c", "core.quotePath=true", "-c", "log.showSignature=false", "-c", "color.ui=false",
       "-c", "diff.indentHeuristic=true", "-c", "diff.interHunkContext=0", "-c", "diff.renameLimit=1000",
       "-c", "i18n.logOutputEncoding=UTF-8"]

# the oldest git that aisignoff runs with: older ones lack options it needs (--diff-merges, --path-format)
# and would read some of the history wrong without saying so. 2.34 is Ubuntu 22.04's git.
MIN_GIT = (2, 34)
_git_version_cache: list = []


def git_version() -> tuple[int, ...] | None:
    """The version of git, as (major, minor, patch); None if git isn't installed or can't say."""
    if not _git_version_cache:
        try:
            out = subprocess.run(["git", "--version"], capture_output=True, text=True, env=git_env()).stdout
        except FileNotFoundError:
            out = ""
        m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", out)
        _git_version_cache.append(tuple(int(g or 0) for g in m.groups()) if m else None)
    return _git_version_cache[0]


def check_git() -> None:
    """Stop (a configuration error) when git is missing or older than MIN_GIT."""
    version = git_version()
    if version is None:
        raise HistoryError("git is not installed (or 'git --version' says no version)")
    if version[:2] < MIN_GIT:
        raise HistoryError(f"git {'.'.join(map(str, version))} is too old: AIsignoff needs git "
                           f"{'.'.join(map(str, MIN_GIT))} or later to read the history")


def comparable(declaration: dict) -> str:
    """A declaration's levels and names as text to compare: not its source, which only says
    where they came from, in words that may change between versions."""
    return json.dumps({k: v for k, v in declaration.items() if k != "source"}, sort_keys=True, ensure_ascii=False)


_safe_directories: list[str] | None = None


def _user_safe_directories() -> list[str]:
    """The safe.directory values of the user's and the system's git configuration (a CI container's checkout
    is owned by another user), which git_env passes on: git reads them only from that configuration."""
    global _safe_directories
    if _safe_directories is None:
        try:
            r = subprocess.run(["git", "config", "--get-all", "safe.directory"], capture_output=True, text=True,
                               encoding="utf-8", errors="surrogateescape")
            _safe_directories = r.stdout.splitlines() if r.returncode == 0 else []
        except OSError:
            _safe_directories = []
    return _safe_directories


def git_env() -> dict[str, str]:
    """The environment for git: English messages, which are passed on in errors, and
    none of the configuration of the user or the machine, so that only the repository's own counts."""
    # GIT_CONFIG_GLOBAL, GIT_CONFIG_NOSYSTEM and no configuration from the environment: another diff
    # algorithm, rename limit, log encoding, ignore-revs file, ... of one machine can't change the levels.
    # safe.directory is passed on: it is the user's decision which repositories git may read
    # GIT_NO_REPLACE_OBJECTS: refs/replace/ are local to a clone, so they'd make one machine see another history
    # GIT_DIFF_OPTS would replace --unified=0, whose hunks are read as the changed lines
    # GIT_GRAFT_FILE: grafts (.git/info/grafts) are local to a clone like replace refs; an empty file turns them off
    # GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE, GIT_ATTR_SOURCE, ...: the repository is the one --root names, read as
    # it is, never through variables of the shell that point git elsewhere
    redirect = {"GIT_DIFF_OPTS", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_DIR", "GIT_WORK_TREE",
                "GIT_INDEX_FILE", "GIT_ATTR_SOURCE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_CEILING_DIRECTORIES", "GIT_SHALLOW_FILE",
                "GIT_REPLACE_REF_BASE", "GIT_DISCOVERY_ACROSS_FILESYSTEM", "GIT_PREFIX",
                "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS"}
    env = {k: v for k, v in os.environ.items()
           if k not in redirect and not k.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))}
    # core.excludesFile: without a global configuration, git still reads the personal ignore file of the XDG folder
    # (~/.config/git/ignore), which would make the files to check depend on the machine
    # core.attributesFile: the same for the personal attributes file (~/.config/git/attributes), whose text and eol
    # rules would change how content that isn't committed yet is read
    settings = [("safe.directory", value) for value in _user_safe_directories()] + [
        ("core.excludesFile", os.devnull), ("core.attributesFile", os.devnull)]
    env.update({f"GIT_CONFIG_KEY_{n}": key for n, (key, _) in enumerate(settings)})
    env.update({f"GIT_CONFIG_VALUE_{n}": value for n, (_, value) in enumerate(settings)})
    # GIT_LITERAL_PATHSPECS: a file name is a file name, never a pattern ("sample[1]" isn't "sample1")
    return {**env, "GIT_LITERAL_PATHSPECS": "1",
            "GIT_CONFIG_COUNT": str(len(settings)), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "LC_ALL": "C", "LANGUAGE": "", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": os.devnull}


def _commit(root: Path, ref: str) -> str | None:
    """The commit a ref names, None if there is none."""
    return (_git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False) or "").strip() or None


def is_merge_preview(head: str) -> bool:
    """Whether the commit HEAD is the merge preview that GitHub made for the pull request of this run. A job of the
    same run that checks out the topic itself has another HEAD, also where the topic contains merge commits."""
    return bool(_MERGE_REF.fullmatch(os.environ.get("GITHUB_REF", ""))) and os.environ.get("GITHUB_SHA") == head


def is_ambiguous(root: Path, rev: str) -> bool:
    """Whether git finds more than one object for the name in REV and picks one by its own order (a tag before a
    branch). Git says so in a warning, whatever follows the name (~1, ^0)."""
    r = subprocess.run([*GIT, "-c", "core.warnAmbiguousRefs=true", "-C", str(root), "rev-parse", "--verify",
                        *git_args([f"{rev}^{{commit}}"])], env=git_env(), capture_output=True)
    return b"is ambiguous" in r.stderr


def _symbolic_branch(root: Path, ref: str, prefix: str) -> str | None:
    """The branch that the symbolic ref REF names below PREFIX. None: it names none there. Read from the full name:
    git's short one depends on which other refs exist ("remotes/origin/main" beside a local branch origin/main)."""
    full = (_git(root, "symbolic-ref", "-q", ref, check=False) or "").removesuffix("\n")
    return full.removeprefix(prefix) if full.startswith(prefix) else None


def current_branch(root: Path) -> str | None:
    """The branch that is checked out. None: HEAD is detached."""
    return _symbolic_branch(root, "HEAD", "refs/heads/")


def known_default_branch(root: Path) -> str | None:
    """The default branch as origin or GitHub's event names it. None: neither does, so a name is only a guess."""
    # actions/checkout sets no origin/HEAD: GitHub's event names the default branch
    return _symbolic_branch(root, "refs/remotes/origin/HEAD", "refs/remotes/origin/") \
        or next(iter(_event_default_branch()), None)


def default_branch_names(root: Path, setting: str | None) -> list[str]:
    """The names the default branch may have: [history] default-branch, else the one origin or GitHub's event
    names, else the first of main and master that exists (both when neither does)."""
    known = setting or known_default_branch(root)
    if known:
        return [known]  # the one the remote names: a local branch named main or master is no other
    # a guess: the first of main and master that exists, so that a checked-out branch with the other name isn't taken
    # for the default branch
    return [n for n in ("main", "master") if _commit(root, f"refs/remotes/origin/{n}")
            or _commit(root, f"refs/heads/{n}")][:1] or ["main", "master"]


class Landing(NamedTuple):
    """The default branch as the checks before the merge select it (landing_branch)."""
    names: tuple[str, ...]  # the names it may have; the first is the authority's
    known: str | None  # what origin or the CI event names
    configured: str | None  # what the committed target's SIGNOFF.toml names
    agreed: bool  # false for a guess, and where KNOWN and CONFIGURED are branches with different tips

    def why(self) -> str:
        """Why it isn't AGREED, for a message."""
        from .config import FILENAME
        if self.known and self.configured:
            return (f"origin or the CI event names {self.known}, and {FILENAME} of the target names "
                    f"{self.configured}")
        return f"{' or '.join(sorted(self.names))} is only a guess"


def landing_branch(root: Path, configured: str | None) -> Landing:
    """The branch a proposal lands on: the one origin or the CI event names, else CONFIGURED, the setting of the
    committed target, else a guess. The proposal's own setting has no say: it can't select the authority that decides
    how the proposal itself is checked."""
    known = known_default_branch(root)
    name = known or configured
    names = [name] if name else default_branch_names(root, None)
    agreed = name is not None
    if known and configured and configured != known:
        # two names of one commit are no disagreement: a change may correct the setting
        tips = [snapshot[1] for n in (known, configured) if (snapshot := target_snapshot(root, n))]
        agreed = len(tips) == 2 and tips[0] == tips[1]
        if agreed:
            names.append(configured)
    return Landing(tuple(names), known, configured, agreed)


def target_snapshot(root: Path, name: str) -> tuple[str, str] | None:
    """The ref and commit of branch NAME as a proposal's target: origin's where it was fetched, else the local branch.
    Commits that only the local branch has aren't on the target, so a proposal that contains them changes them too.
    The estimates for work in progress read branch_tip instead, which takes a local branch that is ahead."""
    for shown, ref in ((f"origin/{name}", f"refs/remotes/origin/{name}"), (name, f"refs/heads/{name}")):
        if commit := _commit(root, ref):
            return shown, commit
    return None


def branch_tip(root: Path, names: list[str]) -> str | None:
    """The tip of the first of NAMES that exists: origin's, or the local branch when it is ahead of origin's (commits
    that aren't pushed yet) or the only one."""
    for n in names:
        remote, local = _commit(root, f"refs/remotes/origin/{n}"), _commit(root, f"refs/heads/{n}")
        if remote and local and is_ancestor(root, remote, local):
            return local
        if remote or local:
            return remote or local
    return None


def commit_of_hash(root: Path, rev: str) -> str | None:
    """The commit whose full hash is REV, None if there is none. Every hash that SIGNOFF.toml, a record file or the
    ignore-revs file stores is a full one (the configuration refuses an abbreviation) and is read this way: as an
    object's name, never a ref's, since a tag or branch with such a name could move and take the levels with it.
    40 digits in a SHA-256 repository are an abbreviation, which git resolves to another, longer name."""
    if not _FULL_HASH.fullmatch(rev or ""):
        return None
    rev = rev.lower()
    return rev if _commit(root, rev) == rev else None


def hash_width(root: Path) -> int | None:
    """The hex digits of a full object name of this repository: 40, or 64 with the SHA-256 object format. None where
    there is no repository."""
    name = _git(root, "rev-parse", "--show-object-format", check=False)
    return None if name is None else 64 if name.strip() == "sha256" else 40


def check_hash_widths(root: Path, config) -> None:
    """Every hash that SIGNOFF.toml and the record files store must be a full object name of this repository, before
    any is resolved: the files can be read without it, so reading them accepts both lengths, and where there is no
    repository this does too (the hashes are then bound to nothing)."""
    stored = [(f"[history] {key}", value) for key, value in
              (("require-trailers-since", config.history.require_trailers_since),
               ("ai-reviews-since", config.history.ai_reviews_since))]
    stored += [(f"{e.filename} [[commits]] entry {e.index}: 'commit'", e.commit) for e in config.commits]
    stored += _attestation_hashes(config.attestations + config.review_attestations)
    if any(value for _where, value in stored) and (problem := _width_problem(root, stored, hash_width(root))):
        raise HistoryError(problem)


def _attestation_hashes(entries: list) -> list[tuple[str, str | None]]:
    from .config import SELF
    return [(f"{a.filename} [[attestations]] entry {a.index}: '{key}'", value) for a in entries
            for key, value in (("commit", None if a.commit == SELF else a.commit), ("blob", a.blob))]


def _width_problem(root: Path, stored: list[tuple[str, str | None]], width: int | None) -> str | None:
    from .config import wrong_width
    return next((f"{where}: {wrong_width(root, value, width)}" for where, value in stored
                 if value and width is not None and len(value) != width), None)


def read_stored_record(root: Path, data: bytes, name: str, width: int | None) -> list:
    """A record file of a commit, read on its own (one a change deletes, or one as it landed): a hash that isn't of
    the repository's WIDTH (hash_width) makes it as invalid as a TOML error does, since every command that loads the
    file stops on either."""
    from .config import ConfigError, parse_record_file
    entries = parse_record_file(data, name)
    if problem := _width_problem(root, _attestation_hashes(entries), width):
        raise ConfigError(problem)
    return entries


def default_tip(root: Path, setting: str | None) -> str | None:
    """The tip of the default branch as lint reads it (HEAD when it is checked out), for the commands that only
    need where it is (badge --commits)."""
    names = default_branch_names(root, setting)
    current = current_branch(root)
    return _commit(root, "HEAD") if current and current in names else branch_tip(root, names)


def _event_default_branch() -> list[str]:
    """The repository's default branch as GitHub Actions' event names it, if it does."""
    name = os.environ.get("GITHUB_EVENT_PATH")
    if not name:
        return []
    try:
        with open(name, encoding="utf-8") as f:
            branch = (json.load(f).get("repository") or {}).get("default_branch")
    except (OSError, ValueError, AttributeError):
        return []
    return [branch] if isinstance(branch, str) and branch else []


def fs_name(name: str) -> str:
    """A name as git gives it (its bytes read as UTF-8, other bytes as surrogates: the form every name has here) as
    the file system takes it in this process, whose encoding may not be UTF-8 (a C or Latin-1 locale): the same
    bytes, so that a file git lists is the file that is opened."""
    return os.fsdecode(name.encode("utf-8", "surrogateescape"))


def git_name(name: str) -> str:
    """The reverse of fs_name: a name as the file system gave it (a folder walked, a path on the command line), in
    the form git gives it."""
    return os.fsencode(name).decode("utf-8", "surrogateescape")


def empty_tree(root: Path) -> str:
    """The tree without files, in the repository's object format: what a root commit is compared with."""
    return _git(root, "hash-object", "-t", "tree", "--stdin", stdin=b"").strip()


def is_ancestor(root: Path, a: str, b: str) -> bool:
    return _git(root, "merge-base", "--is-ancestor", a, b, check=False) is not None


def top_folder(root: Path) -> Path:
    """The top of the repository that ROOT is in, as the file system takes it."""
    # only git's own line end: the folder's name may end in one too
    return Path(fs_name(_git(root, "rev-parse", "--show-toplevel").removesuffix("\n")))


def from_top(root: Path, path: str = ".") -> str:
    """The name from the top of the repository of PATH, a name relative to ROOT: both as git gives them, so no step
    goes through the file system's encoding."""
    return (PurePosixPath(_git(root, "rev-parse", "--show-prefix").rstrip("\n")) / path).as_posix()


def git_args(args) -> list:
    """git's arguments, each name as the bytes git gave it, whatever the file system encoding (which would encode a
    name in its own way, or not at all)."""
    return [a.encode("utf-8", "surrogateescape") if isinstance(a, str) else a for a in args]


def _subcommand(args) -> str:
    """The git command of ARGS, for messages: the first word that isn't an option or the value of -c."""
    return next((a for i, a in enumerate(args) if not a.startswith("-") and (i == 0 or args[i - 1] != "-c")), "")


def _git(root: Path, *args: str, check: bool = True, stdin: bytes | None = None) -> str | None:
    try:
        r = subprocess.run([*GIT, "-C", str(root), *git_args(args)], env=git_env(), capture_output=True, input=stdin)
    except FileNotFoundError:
        raise HistoryError("git is not installed")
    if r.returncode != 0:
        if check:
            raise HistoryError(f"git {_subcommand(args)} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
        return None
    return r.stdout.decode("utf-8", "surrogateescape")


def _git_bytes(root: Path, *args: str, stdin: bytes | None = None) -> bytes | None:
    """git's output as bytes (a blob's content); None if it fails."""
    try:
        r = subprocess.run([*GIT, "-C", str(root), *git_args(args)], env=git_env(), capture_output=True, input=stdin)
    except FileNotFoundError:
        raise HistoryError("git is not installed")
    return r.stdout if r.returncode == 0 else None


def _git_error(root: Path, *args: str) -> str:
    try:
        r = subprocess.run([*GIT, "-C", str(root), *git_args(args)], env=git_env(), capture_output=True)
    except FileNotFoundError:
        return ""
    return r.stderr.decode("utf-8", "replace") if r.returncode else ""


def present(root: Path, path: str) -> bool:
    """Whether the work tree has this file as git tracks it: a file, or a symlink, which git keeps
    as its target text whether or not the target exists (never follow it)."""
    full = root / fs_name(path)
    return full.is_symlink() or full.is_file()


def hash_file(root: Path, path: str) -> str | None:
    """The blob git would store for the work tree's file: for a symlink, the blob of its target
    text, as git stores it (hash-object would read what it points to, or fail when that's missing)."""
    full = root / fs_name(path)
    if full.is_symlink():
        try:
            target = os.fsencode(os.readlink(full))
        except OSError:
            return None
        out = _git(root, "hash-object", "-t", "blob", "--stdin", check=False, stdin=target)
    else:
        out = _git(root, "hash-object", "--", path, check=False)
    return out.strip() or None if out else None


def unavailable_reason(root: Path) -> str | None:
    """Why history can't be used here (None if it can)."""
    try:
        inside = _git(root, "rev-parse", "--is-inside-work-tree", check=False)
    except HistoryError:  # git isn't installed: the annotations declare the files, as outside a work tree (4.5)
        return "system without git"
    if inside is None or inside.strip() != "true":
        return "directory outside a git work tree"
    if (_git(root, "rev-parse", "--is-shallow-repository", check=False) or "").strip() == "true":
        return "shallow clone (check out with fetch-depth: 0)"
    return None


@dataclass(frozen=True)
class Piece:
    """One axis of a declaration (its level and names) and where it comes from."""

    level: str | None
    names: tuple[str, ...]
    source: str
    kind: str  # commit | branch | attestation | file | declared | required
    problems: tuple[str, ...] = ()
    # the AI review axis only: its AI-Review-Findings value ("none", "minor", ...), None: none given
    findings: str | None = None
    report: str | None = None  # the same axis: its AI-Review-Report

    def reviewing(self) -> "Piece":
        """This AI review with the names that can be a reviewer: what each check of who reviewed reads. NAMES stay as
        written, for display."""
        return replace(self, names=reviewer_names(self.names, self.report))


@dataclass
class Part:
    """The lines of a file that share one combined declaration."""

    declaration: Declaration
    errors: list[str]
    lines: int
    runs: list[list[int]]  # [first, last] line numbers, 1-based and inclusive
    kinds: tuple[str | None, ...]  # per axis: where its level comes from (None: nowhere)
    # lines that aren't on the default branch yet and have no declaration for the change: shown,
    # but their errors fail nothing
    advisory: bool = False


def short(sha: str) -> str:
    return sha[:7]


def pieces_from_values(values: dict, source: str, kind: str) -> dict[int, Piece]:
    """Axis index -> Piece for the axes whose level is given (names travel with their level)."""
    out = {}
    for i, (level, names) in enumerate(AXES):
        if values.get(level) is not None:
            v = values.get(names) or ()
            out[i] = Piece(values[level], tuple([v] if isinstance(v, str) else v), source, kind)
    findings = values.get(FINDINGS)
    if 2 in out and isinstance(findings, str) and valid_findings(findings):
        out[2] = replace(out[2], findings=findings_value(findings))
    if 2 in out and values.get(REPORT) is not None:
        out[2] = replace(out[2], report=values[REPORT])
    return out


# the axes a commit message or pull request description declares: generation and human review. Its AI review is A0;
# an AI review is recorded in a record file of the review folder (0.37.0)
MESSAGE_AXES = AXES[:2]


def with_owner_ai(pieces: dict[int, Piece], source: str, kind: str = "commit") -> dict[int, Piece]:
    """The pieces of what a message or [[commits]] entry declares, with its AI review: A0 whenever it declares
    anything, as an annotation's is. An AI review it seems to give is not its own (record files give them)."""
    own = {i: p for i, p in pieces.items() if i < 2}
    return {**own, 2: Piece("A0", (), source, kind)} if own else {}


# a fence: at most three spaces before it (four are an indented code line), as in CommonMark 0.31
_FENCE = re.compile(r"^ {0,3}(```+|~~~+)")
# a key line: the key, and the value without the spaces and tabs around it. No other whitespace is trimmed (contract
# 4.3): a no-break space or a form feed after a level is part of the value, which is then no level
_KEY_LINE = re.compile(r"^([A-Za-z][A-Za-z-]*):[ \t]*(.*?)[ \t]*$")


# inline code: a run of backticks (a whole run, not part of a longer one) up to the next run of the same length
_CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")


def _git_lines(text: str) -> list[str]:
    """The lines of a text as git and GitHub break them: at a newline only (a carriage return before it is left out; one
    at the end of a last line without a newline is part of that line).
    Python's splitlines() also breaks at U+2028, form feeds and other separators, which would read a declaration
    hidden in what renders as one sentence."""
    *ended, last = text.split("\n")
    return [line.removesuffix("\r") for line in ended] + ([last] if last else [])


def _prose_lines(text: str) -> list[str]:
    return [line for _, line in _numbered_prose(text)]


def _numbered_prose(text: str) -> list[tuple[int, str]]:
    """(index, line) of the lines of a message that count, as GitHub shows them (CommonMark 0.31 for these constructs): a template or
    an example quoted in a message declares nothing. A line in a fenced or an indented code block becomes an empty
    line (so it ends the text of a box above it), and an HTML comment is left out. A backtick line whose info string
    has a backtick (inline code at the start of a line) opens no block, and a `<!--` inside inline code opens no
    comment. A fence or a comment that is never closed hides the rest of the message (as GitHub shows a fence, and a
    comment that opens at the start of a line: one rule wherever it opens).
    Deliberately simpler than CommonMark: a line indented by four columns or more never counts, also where
    CommonMark would read it as the continuation of a paragraph or as part of a list item."""
    out, fence, comment = [], None, False
    for at, line in enumerate(_git_lines(text)):
        if comment:
            j = line.find("-->")  # it closes the comment wherever it is: inside a comment there is no inline code
            if j < 0:
                continue
            # a space where it was: no key at the start; and the rest of the line starts no block
            comment, line = False, " " + line[j + 3:]
        elif fence:
            m = _FENCE.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line[m.end():].strip(" \t"):
                fence = None
            out.append((at, ""))
            continue
        elif _indented(line):
            out.append((at, ""))
            continue
        else:
            m = _FENCE.match(line)
            if m and not (m.group(1)[0] == "`" and "`" in line[m.end():]):
                fence = m.group(1)
                out.append((at, ""))
                continue
        line, comment = _without_comments(line)
        out.append((at, line))
    return out


def _indented(line: str) -> bool:
    """A line of an indented code block: text after four columns or more of spaces and tabs (a tab reaches the next
    tab stop of four). Other whitespace isn't indentation, and a line of spaces and tabs only is blank."""
    column = 0
    for c in line:
        if c == " ":
            column += 1
        elif c == "\t":
            column += 4 - column % 4
        else:
            return column >= 4
    return False


def _without_comments(line: str) -> tuple[str, bool]:
    """A line with each HTML comment replaced by a space (removing it never joins the text around it into a key),
    and whether a comment opens on it that it doesn't close. A comment is `<!-->`, `<!--->`, or `<!--` up to the next
    `-->`; one that starts inside inline code (which starts before it) isn't one."""
    at = 0
    while (i := line.find("<!--", at)) >= 0:
        span = _CODE_SPAN.search(line, at)
        if span and span.start() < i:
            at = span.end()
            continue
        if line.startswith(("<!-->", "<!--->"), i):
            end = line.index(">", i) + 1
        elif (end := line.find("-->", i + 4)) >= 0:
            end += 3
        else:
            return line[:i], True
        line, at = line[:i] + " " + line[end:], i + 1
    return line, False


def parse_trailers(text: str, source: str) -> dict[int, Piece]:
    """Axis pieces from 'Key: value' lines (AI-Generation: G2, Reviewed-by: ...) anywhere in a
    message body, outside code blocks. Not only git's trailer paragraph: a Co-authored-by
    paragraph after it, or GitHub's squash co-author block, would hide that silently. Names
    without their level are ignored (Reviewed-by is a common trailer on its own); conflicting
    levels are a problem. Generation and human review only: AI-Review and AI-Reviewed-by lines are
    no part of a message's declaration (0.37.0), and ignored like other keys."""
    levels: dict[str, str] = {}
    names: dict[str, list[str]] = {k: [] for k in LIST_KEYS}
    problems = []
    for line in _prose_lines(text):
        m = _KEY_LINE.match(line)
        if not m:
            continue
        key, v = canonical_key(m.group(1)), m.group(2)
        if key is None or not v or key in (AIR, AI_REVIEWED):  # "Human-Review:" left empty: a template that wasn't filled in declares nothing
            continue
        if key in LEVEL_KEYS:
            if key in levels and levels[key] != v:
                problems.append(Problem(f"{source} has conflicting {key} trailers ({levels[key]}, {v})", key))
                if key == LEVEL_KEYS[0] and _level_value(levels[key]) > _level_value(v):
                    continue  # of conflicting generations the highest stays: the check of a branch compares it
            levels[key] = v
        elif v not in names[key]:
            names[key].append(v)
    # a problem goes with the axis it is about (conflicting Human-Review trailers: the human review), so that a
    # [[commits]] entry that corrects that axis settles it; one that names no axis goes with every axis
    return {i: Piece(levels[level], tuple(names[n]), source, "commit",
                     tuple(x for x in problems if level in error_axes(x)))
            for i, (level, n) in enumerate(MESSAGE_AXES) if level in levels}


_BOX = re.compile(r"^ {0,3}[-*]\s+\[([ xX])\]\s+(.*)$")  # four spaces: an indented code line (_prose_lines)
# a level box; an A box (an old template's AI review) is one, so that its text is no model, but it declares nothing
_BOX_LEVEL = re.compile(r"^\*\*([GHA][0-3])\*\*")
_DECLARING_BOX = re.compile(r"^\*\*([GH][0-3])\*\*")  # the level boxes a message declares with
# a model box: **Name** (Vendor), and the tuning of the gate's ranking after it: [effort=high] (0.28.0)
_BOX_MODEL = re.compile(r"^\*\*([^*:]+)\*\*\s*(\([^()]*\))?\s*(\[[^\[\]]*\])?$")
_BOX_OTHER = re.compile(r"^\*\*Other:\*\*\s*(.*)$")


# a line that starts something of its own, so it doesn't continue the box above it: a key line, or the findings line
_NOT_WRAPPED = re.compile(r"^(?:[A-Za-z][\w-]*:|\s*(?:[-*+]\s+)?[*_]*" + FINDINGS + r"[*_]*\s*:)", re.I)


# a line that starts a block of its own in CommonMark, so it doesn't continue the box above it: a heading, a list
# item, a quote or a thematic break. Not any line that starts with "#", "*" or "-": "**GPT-6** (OpenAI)" wraps
_BLOCK_START = re.compile(r"^ {0,3}(?:#{1,6}(?:[ \t]|$)|[-*+][ \t]|[0-9]+[.)][ \t]|>|([-*_])(?:[ \t]*\1){2,}[ \t]*$)")


def _boxes(text: str) -> list[tuple[bool, str, str]]:
    """The checkbox items of a Markdown text: (ticked, text with wrapped lines joined, the box's own line).
    A box's text ends at a blank line (a code block is one, _prose_lines), a block of its own, a key line or the
    findings line."""
    items: list[list] = []
    joinable = False
    for line in _prose_lines(text):
        m = _BOX.match(line)
        if m:
            items.append([m.group(1) != " ", m.group(2).strip(), m.group(2).strip()])
            joinable = True
        elif joinable and line.strip() and not _BLOCK_START.match(line) and not _NOT_WRAPPED.match(line):
            items[-1][1] += " " + line.strip()
        else:
            joinable = False
    return [(t, x, own) for t, x, own in items]


def _template_line(*keys: str) -> re.Pattern:
    """A line of one of KEYS and its value, as a template is often filled in: in a list, or with the key in bold."""
    return re.compile(rf"^\s*(?:[-*+]\s+)?[*_]*({'|'.join(keys)})[*_]*\s*:[*_]*[ \t]*(.*?)\s*$", re.I)


_FINDINGS_LINE = _template_line(FINDINGS)
_REVIEW_LINE = _template_line(AIR, AI_REVIEWED, REPORT)


def _template_value(m: re.Match) -> str:
    return m.group(2).strip("*_` \t")


def findings_line(text: str) -> str | None:
    """The value of the "AI-Review-Findings:" line of a message ("" if it is left empty), outside
    code blocks and comments; with several lines, the most severe value (an invalid one first, so
    that it is reported), and a line left empty only when no other is filled in. The key may be in
    bold, as a template is often filled in. None: the message has no such line."""
    values = []
    for line in _prose_lines(text):
        m = _FINDINGS_LINE.match(line)
        if m:
            values.append(_template_value(m))
    if not values:
        return None
    worst = worst_findings(values)
    return findings_value(worst) if valid_findings(worst) else worst  # "**Minor.**" is "minor"


def parse_checkboxes(text: str, author: str, source: str) -> dict[int, Piece]:
    """Axis pieces from the ticked checkboxes of a pull request template in a commit message
    (a squash commit with the default message "Pull request title and description"):

        - [x] **G3** AI-autonomous: ...           the generation level (one)
        - [x] **Claude Opus** (Anthropic)         a model that wrote parts of it
        - [ ] **Other:** Some model               another one, if filled in
        - [x] **H1** I ran the tests ...          the highest ticked human review level

    The human review is the commit author's. A boxes (**A0**-**A3**, the AI review of an older
    template) declare nothing: an AI review is recorded in a record file (0.37.0).
    Models count only between the generation and the human review boxes, and boxes in code
    blocks not at all. Generation or human review boxes that are there with none ticked are a
    template that wasn't filled in: they declare nothing. Nothing is returned without any level box."""
    levels, seen, models = _read_boxes(text)
    if not seen:
        return {}
    problems = []
    if len(levels["G"]) > 1:
        problems.append(Problem(f"{source} ticks more than one generation level ({', '.join(levels['G'])})", GEN))
    out = {}
    names = {"G": tuple(models), "H": (author,) if author else ()}
    for i, letter in enumerate("GH"):
        if not levels[letter]:
            continue
        out[i] = Piece(max(levels[letter]), names[letter], f"{source}, pull request checkboxes", "commit",
                       tuple(problems) if i == 0 else ())
    return out


def _read_boxes(text: str) -> tuple[dict[str, list[str]], set[str], list[str]]:
    """The ticked levels by letter, the letters that have a level box (ticked or not), and the ticked models."""
    levels: dict[str, list[str]] = {"G": [], "H": [], "A": []}
    seen: set[str] = set()
    models: list[str] = []
    for ticked, item, own in _boxes(text):
        level = _BOX_LEVEL.match(item)
        if level:
            code = level.group(1)
            seen.add(code[0])
            if code[0] == "G":
                models = []  # the models are the boxes after the last generation level
            if ticked:
                levels[code[0]].append(code)
            continue
        if not ticked or "G" not in seen or "H" in seen:  # models are listed after the generation levels
            continue
        other = _BOX_OTHER.match(item)
        if other:
            if other.group(1).strip():
                models.append(other.group(1).strip())
            continue
        model = _BOX_MODEL.match(own) or _BOX_MODEL.match(item)  # its own line, as the contract reads it (4.3)
        if model:
            models.append(" ".join(x for x in (model.group(1).strip(), model.group(2), model.group(3)) if x))
    return levels, seen, models


def model_box_lines(text: str) -> set[int]:
    """The indices of the lines whose box names a model once it is ticked, as _read_boxes reads them: between the last
    generation box and the first human review box, and outside code and comments."""
    found: set[int] = set()
    seen: set[str] = set()
    for at, line in _numbered_prose(text):
        box = _BOX.match(line)
        if box is None:
            continue
        level = _BOX_LEVEL.match(box.group(2).strip())
        if level is None:
            if "G" in seen and "H" not in seen:
                found.add(at)
            continue
        seen.add(level.group(1)[0])
        if level.group(1)[0] == "G":
            found = set()
    return found


def written_by(text: str) -> list[str]:
    """The models a description names as writers, whether or not its generation level is filled in yet: the ticked boxes
    where it has generation boxes, else its Assisted-by lines."""
    _levels, seen, models = _read_boxes(text)
    if "G" in seen:
        return models
    lines = [m for line in _prose_lines(text) if (m := _KEY_LINE.match(line))]
    return [m.group(2) for m in lines if canonical_key(m.group(1)) == ASSISTED and m.group(2)]


def generation_in_both_forms(text: str) -> list[str]:
    """The generation keys (AI-Generation, Assisted-by) that a description with G boxes, ticked or not, fills in as key
    lines: parse_message reads those lines until a level box is ticked, and written_by the boxes."""
    if "G" not in _read_boxes(text)[1]:
        return []
    filled = {canonical_key(m.group(1)) for line in _prose_lines(text) if (m := _KEY_LINE.match(line)) and m.group(2)}
    return [key for key in MESSAGE_AXES[0] if key in filled]


def parse_landed(body: str, author: str, source: str) -> dict[int, Piece]:
    """parse_message for the message of a commit, whose author is "Name <email>": the human review of
    ticked boxes in a commit authored by a bot (a squashed pull request that a bot opened) is by the
    "Responsible person" the message names, as before the merge. Without one, the author stays the
    name: that a bot can't take responsibility is checked at the gate, before the merge (a bot is
    recognised by its name, which lint doesn't judge in history)."""
    from .pullrequest import is_bot, reviewer
    name = author.split(" <", 1)[0].strip()
    if is_bot(name):
        who, problems, _ = reviewer(body, name)
        author = author if problems else who  # without a usable Responsible person line, the author as written
    pieces, both = parse_message(body, author, source)
    return form_conflicts(pieces, both, body, author, source)


def _form(piece: Piece) -> tuple:
    """What a piece declares, to compare two forms: its level and its names (repeated names count once)."""
    return piece.level, frozenset(piece.names)


def _form_text(piece: Piece) -> str:
    return piece.level + (f" by {'; '.join(piece.names)}" if piece.names else "")


def form_conflicts(pieces: dict[int, Piece], both: bool, body: str, author: str,
                   source: str) -> dict[int, Piece]:
    """PIECES of a message that has key lines and ticked level boxes (BOTH: parse_message says so), with the problem of
    each axis that the two forms both give, but differently: by its level or its names. It is an error of that axis
    only: a [[commits]] entry that gives the axis settles it, each axis on its own. An axis the two forms give alike,
    or that only one of them gives, is declared."""
    if not both:
        return pieces
    lines, boxes = parse_trailers(body, source), parse_checkboxes(body, author.strip(), source)
    out = dict(pieces)
    for i, (level, _) in enumerate(MESSAGE_AXES):
        a, b = lines.get(i), boxes.get(i)
        if a is None or b is None or _form(a) == _form(b) or i not in out:
            continue
        out[i] = replace(out[i], problems=out[i].problems + (Problem(
            f"{source} gives {level} differently as key lines ({_form_text(a)}) and as ticked boxes "
            f"({_form_text(b)}): use one of them, or settle it with a [[commits]] entry that gives {level}", level),))
    return out


def doubled_forms(body: str, author: str) -> list[str]:
    """The axes (their level keys) that a message gives both as a key line and as ticked level boxes, whatever the
    two say. Before the merge that is an error of the description: the boxes' human review is by the commit's author,
    which isn't known yet, so whether the two agree can only be settled once it lands (contract 4.3). History keeps
    form_conflicts' rule: an error only where the two differ."""
    lines, boxes = parse_trailers(body, ""), parse_checkboxes(body, author.strip(), "")
    if not lines or not any(ticked and _DECLARING_BOX.match(item) for ticked, item, _ in _boxes(body)):
        return []
    return [level for i, (level, _) in enumerate(MESSAGE_AXES) if i in lines and i in boxes]


def message_ai_review(text: str) -> str | None:
    """The highest AI review of A1-A3 a message names the way messages declared one before 0.37.0: an AI-Review key
    line or a ticked A box. Lint counts the landed commits that name one. Only record files give AI reviews."""
    found = [m.group(2) for line in _prose_lines(text) if (m := _KEY_LINE.match(line)) and canonical_key(m.group(1)) == AIR]
    found += [level.group(1) for ticked, item, _ in _boxes(text) if ticked and (level := _BOX_LEVEL.match(item))
              and level.group(1)[0] == "A"]
    found = [x for x in found if x in ("A1", "A2", "A3")]
    return max(found) if found else None


def message_ai_review_problems(text: str) -> list[str]:
    """What a pull request description gives of an AI review, which a description no longer declares (0.37.0): an
    AI-Review line with a level other than A0, a ticked A1-A3 box, a filled-in AI-Reviewed-by, AI-Review-Report or
    AI-Review-Findings line, also in the looser form of a template. The check before the merge reports each; an A0 box,
    ticked or not, and "AI-Review: A0" are left as they are (an older template). In history they are never read."""
    where = ("an AI review is recorded in a record file of the review folder: the reviewer adds it to the pull "
             "request's branch ('aisignoff attest --self'), and the description declares generation and human review "
             "only")
    out = []
    for line in _prose_lines(text):
        m = _REVIEW_LINE.match(line)
        value = _template_value(m) if m else ""
        if not value:
            continue
        key = canonical_key(m.group(1), (AIR, AI_REVIEWED, REPORT))
        if key != AIR:
            out.append(f"its {key} line: {where}")
        elif value != "A0":
            out.append(f"its line '{AIR}: {value[:20]}': {where}")
    ticked = sorted({level.group(1) for t, item, _ in _boxes(text) if t and (level := _BOX_LEVEL.match(item))
                     and level.group(1) in ("A1", "A2", "A3")})
    if ticked:
        out.append(f"its ticked {', '.join(ticked)} box: {where}")
    value = findings_line(text)
    if value:
        out.append(f"its {FINDINGS} line: {where}")
    return list(dict.fromkeys(out))


def parse_message(body: str, author: str, source: str) -> tuple[dict[int, Piece], bool]:
    """The declaration in a commit message body or a pull request description: its "Key: value"
    lines, or the ticked checkboxes of a pull request template. One or the other: with both, both
    count (the lines where they overlap) and the second value is true, for form_conflicts. Generation
    and human review only (with_owner_ai adds the A0 of its AI review)."""
    from_trailers = parse_trailers(body, source)
    from_boxes = parse_checkboxes(body, author.strip(), source)
    if from_trailers and not any(ticked and _DECLARING_BOX.match(item) for ticked, item, _ in _boxes(body)):
        from_boxes = {}  # a template left unticked next to "Key: value" lines: the lines declare
    both = bool(from_trailers and from_boxes)
    merged = {**from_boxes, **from_trailers}
    if both and 0 in from_boxes and 0 in from_trailers \
            and _level_value(from_boxes[0].level) > _level_value(from_trailers[0].level):
        merged[0] = from_boxes[0]  # of two generations the highest: the check of a branch compares it
    for i in set(from_boxes) & set(from_trailers):
        # each form's own error (a generation given twice) stays, whichever of the two counts and also where they agree
        problems = dict.fromkeys(from_trailers[i].problems + from_boxes[i].problems)
        merged[i] = replace(merged[i], problems=tuple(problems))
    return merged, both


def unread_names(body: str) -> list[str]:
    """The names keys (Assisted-by, Reviewed-by) of the filled-in key lines of a message that ticks level boxes, where
    no key line gives the level of their axis: the boxes declare that axis, so parse_message doesn't read the line.
    The check before the merge reports them; in history they stay ignored (a landed message never becomes invalid by a
    new check)."""
    if not any(ticked and _DECLARING_BOX.match(item) for ticked, item, _ in _boxes(body)):
        return []
    given = parse_trailers(body, "")
    found = []
    for line in _prose_lines(body):
        m = _KEY_LINE.match(line)
        key = canonical_key(m.group(1)) if m and m.group(2) else None
        if key in (n for _, n in MESSAGE_AXES) and key not in found \
                and not any(n == key and i in given for i, (_, n) in enumerate(MESSAGE_AXES)):
            found.append(key)
    return found


_SHA = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


def _records(out: str) -> list[tuple[str, str, str, str, str]]:
    """(hash, parents, subject, author, message) of each commit in 'git log --format=FORMAT' output."""
    fields = out.split("\0")
    records = []
    for i in range(0, len(fields) - 4, 5):
        sha = fields[i].strip()
        if not _SHA.match(sha):
            raise HistoryError(f"unexpected git log output near {sha[:20]!r}")
        records.append((sha, fields[i + 1], fields[i + 2], fields[i + 3].strip(), fields[i + 4]))
    return records


class Change(NamedTuple):
    status: str
    paths: list[str]
    before: tuple[str, str] | None = None  # (mode, object ID)
    after: tuple[str, str] | None = None


def change_log(out: str) -> list[tuple[str, list[Change]]]:
    """Read the NUL-delimited output of git log --format=%x1e%H with --raw or --name-status."""
    records: list[tuple[str, list[Change]]] = []
    # Recognise a commit header only at the start of a field. Names can contain any byte but NUL.
    fields = out.split("\0")
    k = 0
    while k < len(fields):
        field = fields[k].lstrip("\n")
        if field.startswith("\x1e"):
            records.append((field[1:].strip(), []))
            k += 1
            continue
        if not field or not records:
            k += 1
            continue
        before = after = None
        if field.startswith(":"):
            old_mode, new_mode, old, new, status = field[1:].split()
            before, after = (old_mode, old), (new_mode, new)
        else:
            status = field
        count = 2 if status[:1] in ("R", "C") else 1
        records[-1][1].append(Change(status, fields[k + 1:k + 1 + count], before, after))
        k += 1 + count
    return records


def raw_changes(out: str) -> list[Change]:
    """The changes in the output of one git diff --raw -z."""
    return change_log("\x1e\0" + out)[0][1]


class Snapshot(NamedTuple):
    at: int
    path: str  # relative to the repository, including any project prefix
    mode: str
    blob: str | None  # work tree changes are hashed on demand
    sequence: int
    unit_owner: tuple[int, str]  # last content or type change, even outside the project


class FileHistory:
    """File positions on one first-parent chain, plus its proposed landing and working edits."""

    def __init__(self, root: Path, prefix: str):
        self.root, self.prefix = root, prefix
        self.current: dict[str, Snapshot] = {}
        self.positions: dict[str, list[tuple[int, Snapshot | None]]] = {}
        self.versions: list[list[Snapshot]] = []
        self.blobs: dict[int, dict[str, list[Snapshot]]] = {}  # indexed on demand after the chain is read
        self.moves_in: set[int] = set()
        self.touched: dict[int, set[str]] = {}

    def advance(self, at: int, changes: list[Change]) -> None:
        # Pair against the old tree before changing any paths. Git pairs renames over the whole tree.
        after = {}
        before = set()
        for change in changes:
            old, new = change.paths[0], change.paths[-1]
            status = change.status[0]
            if status != "C":
                before.add(old)
            if change.after is None or not change.after[0].startswith(("100", "120")):
                continue  # deletion or gitlink
            mode, blob = change.after
            previous = self.current.get(old) if status in "MRT" else None
            same_type = previous is not None and previous.mode[:3] == mode[:3]
            stays = old.startswith(self.prefix) == new.startswith(self.prefix)
            if same_type and stays:
                sequence = previous.sequence
            else:
                sequence = len(self.versions)
                self.versions.append([])
                if previous is not None and not stays and new.startswith(self.prefix):
                    self.moves_in.add(sequence)
            owner = previous.unit_owner if same_type and blob == previous.blob else (at, new)
            snap = Snapshot(at, new, mode, None if not blob.strip("0") else blob, sequence, owner)
            self.versions[sequence].append(snap)
            after[new] = snap
        for path in before | after.keys():
            snapshot = after.get(path)
            if snapshot is None and path not in self.current:
                continue
            self.positions.setdefault(path, []).append((at, snapshot))
            if snapshot is None:
                self.current.pop(path, None)
            else:
                self.current[path] = snapshot
        self.touched[at] = {p[len(self.prefix):] for p in after if p.startswith(self.prefix)}

    def position(self, path: str, at: int) -> Snapshot | None:
        positions = self.positions.get(path, ())
        i = bisect_right(positions, at, key=lambda row: row[0])
        return positions[i - 1][1] if i else None

    def descendant(self, sequence: int) -> Snapshot | None:
        last = self.versions[sequence][-1]
        return last if self.current.get(last.path) == last else None

    def sequences_at(self, path: str, blob: str, landed_at: int) -> set[int]:
        found = {s.sequence for at, s in self.positions.get(path, ())
                 if s is not None and at <= landed_at and self.blob(s) == blob}
        current = self.current.get(path)
        if current is not None and self.blob(current) == blob:
            found.add(current.sequence)
        return found

    def blob(self, snapshot: Snapshot) -> str:
        if snapshot.blob is not None:
            return snapshot.blob
        blob = hash_file(self.root, snapshot.path)
        if blob is None:
            raise HistoryError(f"cannot hash {snapshot.path}")
        return blob

    def latest(self, sequence: int, blob: str, limit: int) -> tuple[int, Snapshot] | None:
        """Last tree with this blob, including commits that didn't touch its file."""
        if sequence not in self.blobs:
            blobs: dict[str, list[Snapshot]] = {}
            for snapshot in self.versions[sequence]:
                if snapshot.blob is not None:
                    blobs.setdefault(snapshot.blob, []).append(snapshot)
            self.blobs[sequence] = blobs
        matches = self.blobs[sequence].get(blob, ())
        n = bisect_right(matches, limit, key=lambda snap: snap.at)
        if not n:
            return None
        snapshot = matches[n - 1]
        # The next event at this path was an edit, rename, or end of the sequence.
        positions = self.positions[snapshot.path]
        i = bisect_right(positions, snapshot.at, key=lambda row: row[0])
        return (min(limit, positions[i][0] - 1) if i < len(positions) else limit, snapshot)


class Checked(NamedTuple):
    """One attestation's evidence and its order of recording."""
    pieces: dict
    seq: int
    at: int
    scope: str | None = None  # a commit, or CHANGE for a pending self review
    path: str | None = None  # commit-time path, or current path for self or content
    evidence: tuple[int, Snapshot, bool] | None = None  # None for an exact match, otherwise the evidence snapshot


def entry_identity(e) -> tuple:
    """What an attestation or [[commits]] entry is: what it covers and what it says."""
    return (getattr(e, "path", None), getattr(e, "blob", None), e.commit, e.values)


def match_in_order(base: list, head: list) -> tuple[list[bool], list]:
    """Which entries of HEAD (SIGNOFF.toml of a change) are entries of BASE (of the default branch), matched in their
    order, each base entry once: what is left of the base's entries keeps its order in the change. An entry the change
    copies or moves is new (the order decides which correction or review counts), and the base's entries it doesn't
    keep in order are left over: the ones it removes or moves."""
    flags, left, j = [], [], 0
    keys = [entry_identity(b) for b in base]
    for e in head:
        key = entry_identity(e)
        k = next((n for n in range(j, len(base)) if keys[n] == key), None)
        if k is None:
            flags.append(False)
            continue
        flags.append(True)
        left += base[j:k]  # skipped: removed (gc), or moved past
        j = k + 1
    return flags, left + list(base[j:])


def combine(pieces) -> Declaration:
    """A Declaration from one piece (or None) per axis."""
    values, sources, problems = {}, [], []
    for (level, names), p in zip(AXES, pieces):
        if p is None:
            continue
        for x in p.problems:
            if x not in problems:
                problems.append(x)
        if p.level is None:
            continue
        values[level], values[names] = p.level, list(p.names)
        if p.source not in sources:
            sources.append(p.source)
    if len(pieces) > 2 and pieces[2] is not None and pieces[2].level is not None and pieces[2].findings:
        values[FINDINGS] = pieces[2].findings
    if not values and not problems:
        return Declaration()
    d = Declaration.from_mapping(values, " + ".join(sources) or "history")
    d.problems = problems
    return d


def format_runs(runs: list[list[int]], limit: int = 3) -> str:
    text = ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in runs[:limit])
    more = "" if len(runs) <= limit else f" and {len(runs) - limit} more range(s)"
    return ("line " if len(runs) == 1 and runs[0][0] == runs[0][1] else "lines ") + text + more


def ignore_lines(text: str) -> list[tuple[int, str]]:
    """(line number, entry) of an ignore-revs file, without comments and blank lines: one reading for the target, the
    candidate and a checkout. Lines end as _git_lines ends them. One with another carriage return is an entry as a
    whole, its comment too: it names no commit, and ignored_revs refuses the file."""
    lines = enumerate(_git_lines(text), 1)
    entries = [(number, line if "\r" in line else line.split("#", 1)[0].strip()) for number, line in lines]
    return [(number, entry) for number, entry in entries if entry]


def ignored_revs(root: Path, name: str | None, problems: list[str], tip: str | None = None) -> list[tuple[str, str]]:
    """--ignore-rev options from .git-blame-ignore-revs (or [history] ignore-revs-file).

    Each entry is resolved first: git blame stops at an entry it can't resolve (an
    abbreviated hash, a commit of other history), which must not pass for "not committed"."""
    required = name is not None
    name = name or ".git-blame-ignore-revs"
    if tip is not None:
        entry = _git(root, "ls-tree", tip, "--", name)
        if entry and not entry.startswith("100"):
            raise HistoryError(f"{name}: the blame ignore file must be a regular file of the project")
        text = _git(root, "show", f"{tip}:./{name}") if entry else None
    else:
        path = root / fs_name(name)
        if path.is_symlink():
            raise HistoryError(f"{name} is a symbolic link: the blame ignore file must be a regular file of the project")
        if os.path.lexists(path) and not _git(root, "ls-files", "--", name, check=False) \
                and not _git(root, "ls-files", "--others", "--exclude-standard", "--", name, check=False):
            if required:
                raise HistoryError(f"[history] ignore-revs-file: {name} is ignored by git: commit it, or leave it out")
            return []
        try:
            text = path.read_bytes().decode("utf-8", "surrogateescape")  # as _git reads the committed file
        except (FileNotFoundError, NotADirectoryError):
            text = None
        except IsADirectoryError as e:
            raise HistoryError(f"{name}: the blame ignore file must be a regular file of the project") from e
        except OSError as e:  # no file isn't the same as one that can't be read, whose entries would go missing
            raise HistoryError(f"{name} can't be read: {e.strerror or e}") from e
    if text is None:
        if required:
            raise HistoryError(f"[history] ignore-revs-file: {name} does not exist")
        return []
    ignored = []
    width = hash_width(root)
    for number, rev in ignore_lines(text):
        if "\r" in rev:
            raise HistoryError(f"{name} line {number}: a carriage return inside the line, which git reads as text and an "
                               "editor may show as a line end: end each line with a line feed")
        if re.fullmatch(r"[0-9a-fA-F]{4,64}", rev) and len(rev) != width:
            # git blame itself takes only full hashes from the file: an abbreviation would stop it
            from .config import wrong_width
            raise HistoryError(f"{name} line {number}: {wrong_width(root, rev, width)}")
        sha = commit_of_hash(root, rev) if _FULL_HASH.fullmatch(rev) else None  # a hash, never a name
        if sha is None:
            # only something that looks like a revision is repeated: never a line of another kind of file
            shown = rev if _REV_LIKE.fullmatch(rev) else "the entry"
            problems.append(f"{name} line {number}: {shown} is not a commit of this repository; remove it, "
                                 "or give the full hash")
        else:
            ignored.append((sha, name))
    return ignored


def blame_options(ignore_whitespace: bool, ignored: list[tuple[str, str]]) -> list[str]:
    """The options of every blame. IGNORED: the commits it looks through (ignored_revs)."""
    return (["-w"] if ignore_whitespace else []) + ["--root"] + [arg for sha, _name in ignored for arg in ("--ignore-rev", sha)]


def blame(root: Path, rev: str | None, path: str, first_parent: bool, stop: str | None,
          options: list[str], prefix: str = "") -> list[tuple[str, int, bool, str]]:
    """(commit, its line number there, whether blame stopped there, the file's path there) of
    each line of a file, at a commit or (rev None) in the working tree. 'stop' is the commit
    that blame doesn't look behind: lines from it or before it come back as stopped there,
    with their line number and path in it. Paths are relative to the top of the repository."""
    # an empty --ignore-revs-file first clears the list of a personal blame.ignoreRevsFile
    # --no-textconv: a diff driver's text conversion (git-crypt, a document converter) would move the lines,
    # or fail where it isn't set up
    args = ["blame", "--porcelain", "--no-textconv", "--no-ignore-revs-file", *options] + (["--first-parent"] if first_parent else [])
    out = _git(root, *args, *([f"^{stop}"] if stop else []), *([rev] if rev else []), "--", path)
    from .diff import _unquote
    rows: list[tuple[str, int, bool, str]] = []
    current, line, boundary, names = "", 0, set(), {}
    for row in out.split("\n"):
        if row.startswith("\t"):
            rows.append((current, line, current in boundary, names.get(current, prefix + path)))
            continue
        fields = row.split(" ")
        if len(fields[0]) in (40, 64) and len(fields) >= 3 and fields[1].isdigit():
            current, line = fields[0], int(fields[1])
        elif row == "boundary":
            boundary.add(current)
        elif row.startswith("filename "):
            names[current] = _unquote(row[len("filename "):])
    return rows


class History:
    """Resolves the declaration of each line of a project's files from git history."""

    def __init__(self, root: Path, config, declared: dict[int, Piece] | None = None, base: str | None = None,
                 landed: bool = False, cache=None, *, snapshot: bool = False, proposal_topic: str | None = None,
                 map_files=map, policy: bool = True):
        """declared: the declaration of the change that isn't on the default branch yet (the pull
        request description), None when there is none. base: the commit that change starts from,
        when the caller knows it (aisignoff diff BASE, check-pr --base). landed: HEAD is a commit of
        the default branch, or will be one as it is (a merge queue's commit, a release).
        cache: the BlameCache to read the origins of earlier runs from and record this run's in."""
        check_git()
        self.root = Path(root)
        self.config = config
        check_hash_widths(self.root, config)
        self.snapshot = snapshot
        self.policy = policy
        self.proposal_topic = proposal_topic
        self.problems: list[str] = []
        self.notes: list[str] = []  # for the reader, never a failure
        self._warnings: list[str] = []
        self._word_notes: list[tuple[int, str]] = []  # what the words of history suggest: history_notes
        self.order: dict[str, int] = {}  # the default branch's first-parent commits: sha -> ordinal (1 = oldest)
        self.subjects: dict[str, str] = {}
        self.parents: dict[str, list[str]] = {}
        self._trailers: dict[str, dict[int, Piece]] = {}
        self._message_reviews: set[str] = set()  # landed commits whose message names an AI review (not read)
        self._reverts: dict[str, str] = {}  # commit -> the commit its message says it reverts
        self._ancestor: dict[tuple[str, str], bool] = {}
        self._noted: set[str] = set()
        self._silent: list[str] = []  # commits that look like pull requests, own lines and declare nothing
        self._blank_boxes: dict[str, set[str]] = {}  # landed commit -> the axes ("G", "H") of its unticked level boxes
        self._unfilled: dict[str, list[str]] = {}  # landed pull requests that lack a level: commit -> those axes
        self._resolved: dict[str, str | None] = {}  # see _resolve
        self.head = self._resolve("HEAD")
        if self.head is None:
            # no commit yet (an unborn branch), or a HEAD whose commit git can't read: the latter must not
            # pass for a repository without history
            ref = (_git(self.root, "rev-parse", "--verify", "--quiet", "HEAD", check=False) or "").strip()
            if ref:
                raise HistoryError(f"HEAD is {ref}, but git can't read that commit: "
                                   f"{_git_error(self.root, 'cat-file', '-t', ref).strip() or 'missing or corrupt'}")
        # only git's line end: a folder may begin or end with a space (" pkg/"), and the cache key needs it
        self.prefix = (_git(self.root, "rev-parse", "--show-prefix", check=False) or "").rstrip("\n")
        # the declaration of the change: generation and human review; its AI review is A0, which the records of the
        # review folder that cover its lines raise ("self" records, added to the change)
        if declared is not None:
            declared = with_owner_ai(declared, "the declaration of this change", "declared")
        self.declared = declared
        self.landed = landed
        self._declared_given, self._base_given = declared is not None, base is not None
        self.default_tip: str | None = None  # see _find_base
        self._gate = False  # see gate_rules: not read yet
        self._gate_lock = threading.Lock()
        if not landed and os.environ.get("GITHUB_REF", "").startswith(QUEUE_REF):
            # one workflow command for the pull request's run and the queue's: in the queue's, HEAD is the commit
            # that lands, whose own message declares
            self.landed = True
            self.notes.append("this is a merge queue's run: HEAD is checked as the commit that lands on the "
                              "default branch")
        # the newest commit of the default branch that HEAD contains: what is landed
        self.base = self._find_base(base)
        self._candidate = snapshot and self.head != self.base and self._resolve("HEAD^1") == self.base
        self._load_chain()
        self.newest = len(self.order) + 1  # content that no commit of the default branch has yet
        self._by_ordinal = {n: sha for sha, n in self.order.items()}
        # [history] ai-reviews-since: the AI reviews recorded up to that commit (its own included) count for nothing
        self.ai_since = self._ordinal_of_setting(config.history.ai_reviews_since, "ai-reviews-since")
        self._base_config = False  # see base_config: not read yet
        # the commits of HEAD that aren't on the default branch yet
        self.pending: set[str] = set()
        if self.head and self.head != self.base:
            self.pending = set((_git(self.root, "rev-list", self.head, f"^{self.base}", "--",
                                     check=self.snapshot) or "").split())
        self._head_modes: dict[str, str] = {}
        self.head_files = self._tree(self.head, self._head_modes if snapshot else None) if self.head else {}
        self.base_blobs = self._tree(self.base) if self.base else {}
        self.changes = self._load_changes()
        if self._declared_given:
            self.base_config()  # a declared change stops on a default branch that can't be read (exit code 2)
        self.corrections = self._load_corrections()
        self._check_branch_generations()
        self.since = self._ordinal_of_setting(config.history.require_trailers_since)
        self._ignored = self._ignore_revs()
        self.blame_options = blame_options(config.history.ignore_whitespace, self._ignored)
        self.cache = cache.open(self) if cache is not None and self.base else None
        self.converted = set() if snapshot else self._converted()  # before the files are resolved, which runs in threads
        self.gone: list = []  # attestations of files deleted since: they cover no line
        self.attestation_keys: list[tuple] = []  # (attestation, its Checked)
        self.origins: dict[str, set[tuple]] = {}  # the different origins of the lines of each file resolved

        self._reports: set[str] | None = None  # see _new_reports: not read yet
        self._record_orders: dict[str, int] | None = None
        self._evidence: dict[tuple[int, Snapshot, bool], frozenset[tuple]] = {}
        self._map_files = map_files
        self._file_history: FileHistory | None = None
        self._file_history_lock = threading.Lock()
        self._preview_removed: set[str] = set()
        removed = self.base_blobs.keys() - self.head_files.keys()
        if self.base and self.head and self.head != self.base and removed:
            if self.base in _git(self.root, "rev-list", "--first-parent", self.head, "--").splitlines():
                self._preview_removed = {self.prefix + path for path in removed}
        self._target_paths: dict[str, dict[str, set[str]]] = {}
        self._owned_paths: dict[str, dict[str, set[str]]] | None = None
        self._target_origins: dict[str, list[tuple]] = {}
        self._top = top_folder(self.root)
        self._check_entries()
        self.attestations = self._load_attestations()
        evidence = dict.fromkeys(t.evidence for _, t in self.attestation_keys if t.evidence is not None)
        self._evidence.update(zip(evidence, self._map_files(self._read_evidence, evidence)))
        self._map_files = map  # later policy and GC queries may run after the file workers have closed

    # ------------------------------------------------------------ the default branch
    def _default_tip(self) -> str | None:
        """The tip of the default branch: HEAD when it is checked out, else origin's (or the local
        one, when that is ahead of it or the only one)."""
        name = self.config.history.default_branch
        names = default_branch_names(self.root, name)
        current = current_branch(self.root)
        if current and current in names:
            return self.head
        # a pull request's run must know what has landed; so must --landed
        needed = bool(name) or self.landed or self._declared_given or self._base_given
        if self.landed:
            # HEAD lands as it is (a merge queue's commit, a release): its first-parent history is the default branch's
            return self.head
        return self._branch_tip(names, report=needed)

    def _branch_tip(self, names: list[str], report: bool = False) -> str | None:
        tip = branch_tip(self.root, names)
        if tip is None and report:
            name = names[0]
            if self.config.history.default_branch:
                # a setting that names nothing: the configuration is wrong, whatever the command
                raise HistoryError(f"[history] default-branch: there is no branch {name} here (neither "
                                   f"origin/{name} nor {name}); fetch it (in CI: fetch-depth: 0), or correct the setting")
            self.problems.append("there is no default branch here (none of " + ", ".join(names) + " as origin/<name> "
                                 "or a local branch), so every commit of HEAD counts as landed and nothing is "
                                 "checked as the change. Set default-branch in [history] of SIGNOFF.toml, and "
                                 "fetch it in CI (fetch-depth: 0)")
        return tip

    def _find_base(self, base: str | None) -> str | None:
        if self.head is None:
            return None
        if self.snapshot:
            self.default_tip = base
            return base
        tip = self._default_tip()
        self.default_tip = tip  # the default branch as it is now: the gate's rules are the ones it has (gate_rules)
        landed = self.head
        if tip and tip != self.head:
            # the commits of the default branch that HEAD doesn't have, newest first: the one below them is it
            ahead = (_git(self.root, "rev-list", "--first-parent", tip, f"^{self.head}", "--", check=False) or "").split()
            landed = (self._resolve(ahead[-1] + "^") if ahead else tip) or self.head
        if base is None or self.declared is None:
            return landed
        # only diff comes here: BASE is its argument, and check-pr reads a snapshot
        start = self._resolve(base)
        if start is None or not self.is_ancestor(start, self.head):
            self.problems.append(f"diff: the base {short(base)} is not in the history of HEAD, so it's unclear which "
                                 "lines are new; the declaration was not applied")
            self.declared = None
            return landed
        if start != landed and self.is_ancestor(landed, start) and tip and self.is_ancestor(start, tip):
            # the base is in the default branch, but only through a merge that HEAD doesn't have (a stacked
            # branch whose parent was merged): which lines are new can't be told from here, and dropping the
            # declaration would let the change pass undeclared
            self.problems.append(f"diff: the base {short(base)} is in the default branch only through a merge that "
                                 "HEAD doesn't have, so the declaration was not applied: take the default branch "
                                 "in (merge or rebase) and run diff again")
            self.declared = None
            return landed
        if start != landed and self.is_ancestor(landed, start):
            # the change goes into a branch that isn't the default branch: a pull request into a pull request
            self.notes.append("this change doesn't go into the default branch: only the pull request that lands "
                              "its lines there declares them, so the declaration given for it was not applied")
            self.declared = None
            return landed
        if start != landed and self.is_ancestor(start, landed):
            # a stale base: the commits between it and what HEAD has of the default branch are that branch's own
            return landed
        return start

    def _tree(self, rev: str, modes: dict[str, str] | None = None) -> dict[str, str]:
        """path (relative to root) -> blob of the files of a commit."""
        out = _git(self.root, "ls-tree", "-r", "-z", rev)
        tree = {}
        for row in out.split("\0"):
            meta, _, name = row.partition("\t")
            if name:
                mode, _, blob = meta.split()
                tree[name] = blob
                if modes is not None:
                    modes[name] = mode
        return tree

    def _load_changes(self) -> dict[str, tuple[str | None, list[int], list[int]]]:
        """path -> (its path on the default branch, the lines removed there, the lines added here)
        for the files that differ from the default branch: the change that hasn't landed."""
        if self.base is None:
            return {}
        from .diff import DiffError, changed_lines
        try:
            found = changed_lines(self.root, self.base, self.config.history.ignore_whitespace,
                                  tip=self.head if self.snapshot else None)
        except DiffError as e:
            raise HistoryError(str(e))
        return {new: (old, removed, added) for (old, new), (removed, added) in found.items() if new}

    # ------------------------------------------------------------ commits
    def _load_chain(self) -> None:
        if self.base is None:  # no commit yet
            return
        records = _records(_git(self.root, "log", "--first-parent", f"--format={self.FORMAT}", self.base, "--"))
        for i, record in enumerate(records):
            self.order[record[0]] = len(records) - i
            self._remember(*record)

    # hash, parents, subject, author and message, each ended by NUL, which a commit message can't
    # contain (unlike any other separator, so a message can't pass for another commit's record)
    FORMAT = "%H%x00%P%x00%s%x00%an <%ae>%x00%B%x00"

    def _remember(self, sha: str, parents: str, subject: str, author: str, message: str) -> None:
        """A commit's own declaration (its message, the subject line aside) and what else is needed of it."""
        self.subjects[sha] = subject.strip()
        self.parents[sha] = parents.split()
        body = message.partition("\n")[2]
        pieces = parse_landed(body, author, self.describe(sha))  # with the axes that its two forms give differently
        self._trailers[sha] = pieces
        if sha in self.order:
            # the template's level boxes, left unticked: a message that a pull request's description became
            blank = {m.group(1)[0] for ticked, _, own in _boxes(body) if not ticked
                     for m in [_DECLARING_BOX.match(own)] if m}
            if blank:
                self._blank_boxes[sha] = blank
        if sha in self.order and message_ai_review(body):
            # an AI review in the way messages gave one before 0.37.0: not read, only counted for a note
            self._message_reviews.add(sha)
        revert, pr = REVERT.search(body), REVERT_PR.search(body)
        if revert:
            self._reverts[sha] = short(revert.group(1))
        elif pr:
            self._reverts[sha] = pr.group(1)
        elif REVERT_SUBJECT.match(subject.strip()):
            self._reverts[sha] = "an earlier change"

    def describe(self, sha: str) -> str:
        subject = self.subjects.get(sha, "")
        if len(subject) > 48:
            subject = subject[:47] + "…"
        return f"commit {short(sha)}" + (f" ({subject})" if subject else "")

    def _resolve(self, rev: str) -> str | None:
        """The commit REV names, None if none; asked once per run (refs don't move while it runs)."""
        if rev in self.order:
            return rev  # the first-parent log already read this commit
        if rev not in self._resolved:
            if _FULL_HASH.fullmatch(rev):
                self._resolved[rev] = commit_of_hash(self.root, rev)
            else:
                out = _git(self.root, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{rev}^{{commit}}", check=False)
                self._resolved[rev] = out.strip() if out else None
        return self._resolved[rev]

    def _check_branch_generations(self) -> None:
        """Before the merge, the description declares every line of the change: a commit of its branch that says
        a higher AI-Generation is an error of the change, whatever lines it left (a commit that only deletes
        lines too)."""
        if self.declared is None or 0 not in self.declared:
            return
        top = self.declared[0].level
        pending = self.pending
        if self.proposal_topic not in (None, self.head):
            pending = pending - {self.head}  # a merge preview of the topic: no commit of its branch, and nobody's words
        for sha in sorted(pending):
            own = self.commit_pieces(sha).get(0)  # reads the commit, and its parents
            # a merge inside the branch counts like any of its commits: one that landed a pull request into this one
            # with a higher AI-Generation is part of the change
            if own is not None and _level_value(own.level) > _level_value(top):
                self.problems.append(f"AI-Generation: {self.describe(sha)} says {own.level}, above the {top} of the pull "
                                     "request: declare the highest generation of the change in its description")

    def _load_corrections(self) -> dict[str, dict[int, Piece]]:
        out: dict[str, dict[int, Piece]] = {}
        for entry in self.config.commits:
            sha = self._resolve(entry.commit)
            where = f"{entry.filename} [[commits]] entry {entry.index}"
            if sha is None:
                self.problems.append(f"{where}: {entry.commit} is not a commit of this repository")
                continue
            if sha not in self.order and not self.is_ancestor(sha, "HEAD"):
                self.problems.append(f"{where}: {entry.commit} is not in the history of HEAD (rebased or "
                                     "squashed away?), so it declares nothing")
                continue
            source = f"{entry.filename} [[commits]] {short(sha)}"
            pieces = pieces_from_values(entry.values, source, "commit")
            if sha not in self.order:
                # only the commit that landed a line declares it (0.27.0): an entry for another one would only seem to
                self.problems.append(f"{where}: {entry.commit} isn't a commit of the default branch's first-parent "
                                     "history (a commit inside a pull request), which declares nothing: correct the "
                                     "merge or squash commit that landed it, and delete this entry")
            out.setdefault(sha, {}).update(pieces)
        return out

    def _check_entries(self) -> None:
        """Each [[commits]] entry of SIGNOFF.toml must be a valid declaration of its commit (the
        commit's message, corrected by the entry), under the built-in rules (and the gate's, for a new one), also when
        the commit owns no line that is checked: a correction that breaks the rules isn't recorded
        quietly. An entry that leaves an axis undeclared is checked on the axes it has."""
        late = self.newest
        landed = self._landed_entries(late) if self.config.commits else []
        for entry, at in zip(self.config.commits, landed):
            sha = self._resolve(entry.commit)
            if sha is None or sha not in self.corrections:
                continue  # reported by _load_corrections
            pieces = pieces_from_values(entry.values, "the correction", "commit")
            axes = set(pieces)
            new = at >= late
            corrected = self.commit_pieces(sha)
            if new:
                corrected.update(pieces)  # judge this entry even if a later one supplies the same axis
            d = combine([corrected.get(i) for i in range(3)])
            # a landed entry too is judged on the axes it sets: the commit's AI review is its message's, which no entry
            # can change (a recorded review replaces it on the lines it covers, where the lines show it)
            keys = {LEVEL_KEYS[i] for i in axes}
            if new:
                # judged with the rules of each file whose lines the commit landed and that is still there (the rules
                # for "**" when there is none): a path's stricter rule applies to a correction of its lines as well
                found = []
                for path in sorted(p for p in self.commit_targets(sha) if not self._held(p)) or [None]:
                    found += [e for e in judge(d, self.gate_rules(), path=path, axes=axes) if e not in found]
            else:
                found = [e for e in validate(d) if keys & set(error_axes(e))]
            errors = [e for e in found if not e.startswith("missing ")]
            for error in errors:
                self.problems.append(f"{entry.filename} [[commits]] entry {entry.index} ({short(entry.commit)}): {error}")

    def _ignore_revs(self) -> list[tuple[str, str]]:
        ignored = ignored_revs(self.root, self.config.history.ignore_revs_file, self.problems,
                               tip=self.head if self.snapshot else None)
        if self.snapshot and self.base:
            self._check_new_ignored(ignored)
        return ignored

    def _check_new_ignored(self, ignored: list[tuple[str, str]]) -> None:
        """An entry that takes effect with this change names a commit that has landed. A commit of the change itself
        is gone after a squash merge, and one inside a merged branch owns no line. The entries the target already
        reads stay as they are, whatever they name."""
        from .pullrequest import ignore_entries
        before = self.base_config()
        old = ignore_entries(self.root, self.base, before)
        for sha, name in ignored:
            if sha not in old and sha not in self.order:
                self.problems.append(f"{name} lists {sha[:12]}, which isn't a commit of the default branch's first-parent "
                                     "history: a squash merge or a fresh clone doesn't have it. Land the reformatting "
                                     "first, then list the commit that landed it in a follow-up pull request")

    def _ordinal_of_setting(self, rev: str | None, key: str = "require-trailers-since") -> int | None:
        if rev is None:
            return None
        sha = self._resolve(rev)
        if sha is None or sha not in self.order:  # a setting that names nothing
            raise HistoryError(f"[history] {key}: {rev} is not a commit of the default branch")
        return self.order[sha]

    def ai_reviews_reset(self, sha: str | None) -> bool:
        """Whether [history] ai-reviews-since resets an AI review recorded by commit SHA of the default branch."""
        return self.ai_since is not None and sha is not None and sha in self.order and self.order[sha] <= self.ai_since

    def commit_pieces(self, sha: str) -> dict[int, Piece]:
        """The declaration of a commit: its message, corrected axis by axis by [[commits]]; its AI review is A0
        whenever it declares anything (the record files raise it, 0.37.0)."""
        if sha not in self._trailers:  # a commit that isn't on the default branch's first-parent chain
            # "--": a file can have the name of the commit. A commit that can't be read stops the command (exit code 2):
            # an empty message would pass for one that declares nothing
            self._remember(*_records(_git(self.root, "log", "-1", f"--format={self.FORMAT}", sha, "--"))[0])
        pieces = dict(self._trailers[sha])
        pieces.update(self.corrections.get(sha, {}))
        return with_owner_ai(pieces, self.describe(sha))

    def is_ancestor(self, a: str, b: str) -> bool:
        if (a, b) not in self._ancestor:
            self._ancestor[(a, b)] = is_ancestor(self.root, a, b)
        return self._ancestor[(a, b)]

    def _note_owner(self, sha: str, declares: bool, required: bool) -> None:
        """Warnings about a commit that owns lines without declaring them, where that is easy to miss."""
        if sha in self._noted:
            return
        self._noted.add(sha)
        if declares or required:
            return
        reverts = self._reverts.get(sha)  # by its own message: what is inside a merge declares nothing
        if reverts:
            self._word_notes.append((-self.order.get(sha, 0), f"{self.describe(sha)} reverts {reverts} and declares nothing: the "
                                  "lines it restored take the file-level declaration. Declare it with the levels of "
                                  f'what it restored: [[commits]] commit = "{sha[:12]}"'))
        elif PULL_REQUEST.search(self.subjects.get(sha, "")):
            self._silent.append(sha)

    def _note_unfilled(self, sha: str, pieces: tuple) -> None:
        """Remember a landed commit that looks like a pull request and lacks a generation or human review level: the
        message that landed may be older than the description it was checked with (landing_hints)."""
        missing = [letter for letter, p in zip("GH", pieces) if p is not None and p.kind == "required" and p.level is None]
        if not missing or sha in self._unfilled:
            return
        if PULL_REQUEST.search(self.subjects.get(sha, "")) or set(missing) & self._blank_boxes.get(sha, set()):
            self._unfilled[sha] = missing

    def landing_hints(self) -> list[str]:
        """For lint: where a landed pull request lacks a level, the merge box may have held an older text than the
        description that the check before the merge read. One line for all such commits, newest first."""
        found = sorted(self._unfilled, key=lambda sha: -self.order.get(sha, 0))
        if not found:
            return []
        more = f" and {len(found) - 2} more" if len(found) > 2 else ""
        axes = {a for sha in found for a in self._unfilled[sha]}
        args = (["-g G<n> --assisted-by \"<model>\""] if "G" in axes else []) + \
               (["-H H<n> --reviewed-by \"<name>\""] if "H" in axes else [])
        return [f"{', '.join(self.describe(s) for s in found[:2])}{more} landed as a pull request without "
                f"{' and '.join({'G': 'a generation', 'H': 'a human review'}[a] for a in 'GH' if a in axes)} level: the "
                "message that landed may be older than the description, since the merge box can hold an older text "
                "(reload the pull request page before you merge). Correct it in a pull request with 'aisignoff correct "
                f"{short(found[0])} {' '.join(args)}': {LANDED_OLDER_URL}"]

    def warnings(self) -> list[str]:
        """What lint shows without failing (lint --strict fails on them): facts about the configuration, never a
        reading of the words of history, which history_notes gives."""
        out = list(dict.fromkeys(self._warnings))
        for sha, name in self._ignored:
            # the file is for reformatting, which a merge never is: blame gives the lines it brought to the commits
            # before it. What the listed commit's message declares is a word of history: history_notes says it
            if self._is_merge(sha):
                out.append(f"{name} lists {self.describe(sha)}, which is a merge: blame gives the lines it changed to "
                           "the commits before it, with their levels. List only commits that reformat")
        return out

    def _is_merge(self, sha: str) -> bool:
        parents = (_git(self.root, "rev-list", "--parents", "-n", "1", sha, "--", check=False) or "").split()[1:]
        return len(parents) > 1

    def history_notes(self) -> list[str]:
        """What the words of history suggest (a subject like a pull request's, a revert, a misspelt findings
        line, an undeclared merge of declared commits): shown for the reader, never a failure, also not of
        lint --strict, since lint doesn't judge the words of what has landed (0.28.0)."""
        # those about owners come from the threads that resolve the files: newest commit first, whatever the
        # order the threads ran in
        out = list(dict.fromkeys(text for _, text in sorted(set(self._word_notes))))
        for sha, name in self._ignored:
            # a listed commit that declares levels gives its lines back to the commits before it, which is a quiet way
            # to lower them. Only the landed message says so: a note, not a warning that fails lint --strict (contract 10)
            if self._is_merge(sha):
                continue  # warnings() has it
            declares = bool(self.commit_pieces(sha))
            why = ("declares levels" if declares else "looks like a pull request"
                   if PULL_REQUEST.search(self.subjects.get(sha, "")) else None)
            if why:
                out.append(f"{name} lists {self.describe(sha)}, which {why}: blame gives the lines it changed to the "
                           "commits before it, with their levels. List only commits that reformat")
        # the AI reviews messages gave before 0.37.0 aren't read: say so once, with where they go now, for the commits
        # that no record entry names yet
        from .config import SELF
        named = {self._resolve(a.commit) for a in self.config.review_attestations if a.commit and a.commit != SELF}
        named |= {t.scope for a, t in self.attestation_keys if a.commit == SELF}
        found = sorted((sha for sha in self._message_reviews if not self.ai_reviews_reset(sha) and sha not in named),
                       key=lambda sha: -self.order.get(sha, 0))
        if found:
            out.append(f"{len(found)} landed commit(s) name an AI review in their message (newest: "
                       f"{self.describe(found[0])}), which isn't read: an AI review is recorded in a record file of the "
                       "review folder. Use 'aisignoff attest' to record them anew ('To 0.37' in the upgrading guide)")
        # commits up to require-trailers-since are accepted as they are
        silent = [sha for sha in set(self._silent) if self.since is None or self.order.get(sha, 0) > self.since]
        if silent:
            silent = sorted(silent, key=lambda sha: -self.order.get(sha, 0))
            more = f" and {len(silent) - 2} more" if len(silent) > 2 else ""
            out.append(f"{len(silent)} commit(s) that look like pull requests declare nothing: "
                       f"{', '.join(self.describe(s) for s in silent[:2])}{more}. Their lines take the file-level "
                       "declaration. Declare them with [[commits]] entries, or accept them as they are with [history] "
                       "require-trailers-since = \"<a later commit>\", which requires a declaration from the commits "
                       "after it")
        return out

    # ------------------------------------------------------------ attestations
    def _load_attestations(self) -> dict[str | None, list[Checked]]:
        """Reviews indexed by their current target paths, in recording order."""
        out: dict[str | None, list[Checked]] = {}
        base = self.base_config() if self.declared is not None else None
        if self.declared is not None:
            flags, _ = match_in_order(base.attestations if base else [], self.config.attestations)
            for attestation, landed in zip(self.config.attestations, flags):
                if not landed:
                    where = f"{attestation.filename} [[attestations]] entry {attestation.index}"
                    claim = Declaration.from_mapping(attestation.values, where)
                    self.problems.extend(f"{where}: {e}" for e in judge(claim, None, axes={1}))
        entries = self._recorded_order(list(self.config.attestations), self.config.review_attestations)
        # by identity: entries compare field by field, which for each of them over all the others is quadratic
        records = {id(a) for a in self.config.review_attestations}
        for seq, (a, pending, at) in enumerate(entries):
            where = f"{a.filename} [[attestations]] entry {a.index}"
            if id(a) in records and not pending and self.ai_since is not None and at <= self.ai_since:
                self.gone.append(a)
                continue
            new = id(a) in records and pending
            got = self._attestation(a, where, seq, self.problems, self._warnings, at, new=new)
            if new:
                self._review_record(a, where, got if isinstance(got, Checked) else None)
            if got == "gone":
                self.gone.append(a)
            elif isinstance(got, Checked):
                self.attestation_keys.append((a, got))
                if got.pieces:
                    for path in self._review_targets(got):
                        out.setdefault(path, []).append(got)
        return out

    def _review_targets(self, target: Checked) -> set[str | None]:
        if target.scope not in (None, CHANGE):
            return self.commit_targets(target.scope, target.path)
        return {target.path}

    def _files(self) -> FileHistory:
        with self._file_history_lock:
            if self._file_history is None:
                self._file_history = self._read_file_history()
            return self._file_history

    def _read_file_history(self) -> FileHistory:
        index = FileHistory(self._top, self.prefix)
        raw = ("-M", "--raw", "--no-abbrev", "-z")
        if self.base:
            for sha, changes in self._file_steps(self.base):
                index.advance(self.order[sha], changes)
        if self.head and self.head != self.base:
            parent = self.base or empty_tree(self._top)
            diff = _git(self._top, "diff", "--no-ext-diff", *raw, parent, self.head, "--")
            index.advance(self.newest, raw_changes(diff))
        if self.snapshot:
            return index
        work = _git(self._top, "diff", "--no-ext-diff", *raw, self.head, "--") if self.head else ""
        changes = raw_changes(work)
        untracked = _git(self.root, "ls-files", "--others", "--exclude-standard", "-z")
        for path in untracked.split("\0"):
            if path and present(self.root, path) and self.prefix + path not in index.current:
                mode = "120000" if (self.root / fs_name(path)).is_symlink() else "100644"
                changes.append(Change("A", [self.prefix + path], after=(mode, "0")))
        index.advance(self.newest + 1, changes)
        return index

    def _file_steps(self, span: str) -> list[tuple[str, list[Change]]]:
        log = _git(self._top, "log", "--first-parent", "--diff-merges=first-parent", "--root", "--reverse",
                   "--format=%x1e%H", "-M", "--raw", "--no-abbrev", "-z", span, "--")
        return change_log(log)

    def _content_binding(self, path: str, blob: str, at: int) -> tuple[int | None, str | None]:
        index = self._files()
        full = self.prefix + path
        if at == 0:  # human tables have order, but no recording commit
            sequences = index.sequences_at(full, blob, self.newest - 1)
            if len(sequences) > 1:
                return None, (f"ambiguous human attestation of {path} ({blob[:7]}): the path and blob occur in more "
                              "than one file sequence; re-attest under the current name or use a commit target")
            return next(iter(sequences), None), None
        snapshot = index.position(full, at)
        return (snapshot.sequence if snapshot is not None else None), None

    def _content_target(self, a, where: str, seq: int, problems: list, warnings: list, at: int,
                        new: bool = False) -> Checked | str | None:
        index = self._files()
        # a new AI review of content that never landed is refused: once recorded, it would cover the lines of a later
        # change that brings this content. One that has landed already can only be warned about
        unbound = problems if new else warnings
        recording = self.newest + 1 if at == self.newest and a.filename not in self.head_files else at
        sequence, problem = self._content_binding(a.path, a.blob, recording)
        if problem:
            problems.append(f"{where}: {problem}")
            return None
        if self.prefix + a.path not in index.positions:
            problems.append(f"{where}: {a.path} does not exist in first-parent history or the current tree")
            return None
        if sequence is None:
            unbound.append(f"{where}: the checked content of {a.path} ({a.blob[:7]}) has no bound snapshot "
                           "in first-parent history, so the attestation counts for no line; attest the landed file")
            return "gone"
        current = index.descendant(sequence)
        exact = current is not None and index.blob(current) == a.blob
        latest = index.latest(sequence, a.blob, self.newest - 1) if not exact else None
        if not exact and latest is None:
            unbound.append(f"{where}: the checked content of {a.path} ({a.blob[:7]}) has no snapshot in the "
                           "file's first-parent sequence, so the attestation counts for no line; attest the landed file")
            return "gone"
        if current is None:
            return "gone"
        path = current.path[len(self.prefix):]
        evidence = None
        if latest is not None:
            ordinal, snapshot = latest
            evidence = (ordinal, snapshot, self._is_unit(path))
        annotation = self.config.match(path)
        if annotation is not None and annotation.precedence == "override":
            warnings.append(f'{where}: {path} is declared by an annotation with precedence = "override", '
                            "so the attestation doesn't count; change the annotation instead")
        return Checked(self._attestation_pieces(a), seq, at, path=path, evidence=evidence)

    def _read_evidence(self, target: tuple[int, Snapshot, bool]) -> frozenset[tuple]:
        ordinal, snapshot, unit = target
        if unit:
            owner, name = snapshot.unit_owner
            origins = [self._landed_origin(self._by_ordinal.get(owner), name, None)]
        else:
            sha = self._by_ordinal[ordinal]
            path = snapshot.path[len(self.prefix):]
            rows = self._base_blame(path) if sha == self.base else self._blame(sha, path, True, None)
            origins = self._text_origins(rows)
        return frozenset(o for o in origins if o[1] is not None)

    def checked_blob(self, path: str, rev: str | None, human: bool) -> str:
        """The writer uses the same file binding and first-parent snapshot lookup as the reader."""
        index = self._files()
        current = index.current.get(self.prefix + path)
        if current is None:
            raise HistoryError(f"cannot establish the recording path {path} in the current tree")
        current_blob = blob = index.blob(current)
        if rev:
            sha = self._resolve(f"{rev}^{{commit}}")  # an option's revision: whatever git resolves, not a stored hash
            if sha is None:
                raise HistoryError(f"{rev} is not a commit")
            if sha in self.order or sha == self.head:
                at = self.order.get(sha, self.newest)
                old = next((s for s in reversed(index.versions[current.sequence]) if s.at <= at), None)
            else:
                old = self._side_position(index, current.sequence, sha)
            if old is None:
                raise HistoryError(f"cannot establish the historical path of {path} at {rev} in its file sequence")
            blob = index.blob(old)
        if current_blob != blob and index.latest(current.sequence, blob, self.newest - 1) is None:
            raise HistoryError(f"{path} at {rev} has no matching snapshot in the file's first-parent sequence; "
                               "attest the landed file or review the landing commit")
        if human:
            sequence, problem = self._content_binding(path, blob, 0)
            if problem:
                raise HistoryError(problem)
            if sequence != current.sequence:
                raise HistoryError(f"{path} and the selected blob do not identify the current file sequence; "
                                   "attest the current content or use a commit target")
        # Reading the object is required when the selected bytes come from a commit.
        if rev:
            _git(self._top, "cat-file", "-e", f"{blob}^{{blob}}")
        return blob

    def _side_position(self, index: FileHistory, sequence: int, sha: str) -> Snapshot | None:
        """Find the selected path via the fork. These snapshots select bytes only."""
        anchor = next((s for s in reversed(index.versions[sequence]) if s.at <= self.newest), None)
        if self.head != self.base and anchor is not None:
            # A topic's intermediate snapshots can select bytes too, including a file it added.
            steps = self._file_steps(self.head)
            if any(commit == sha for commit, _ in steps):
                topic = FileHistory(self._top, self.prefix)
                for i, (commit, changes) in enumerate(steps, start=1):
                    topic.advance(i, changes)
                    if commit == sha:
                        at = i
                tip = topic.current.get(anchor.path)
                return (next((s for s in reversed(topic.versions[tip.sequence]) if s.at <= at), None)
                        if tip else None)
        chain = _git(self._top, "rev-list", "--first-parent", sha, "--").splitlines()
        fork = next((c for c in chain if c in self.order), None)
        if fork is None:
            return None
        at = self.order[fork]
        old = next((s for s in reversed(index.versions[sequence]) if s.at <= at), None)
        if old is None:
            # A file born after the fork can still identify exact bytes under its birth name.
            birth = index.versions[sequence][0]
            row = _git(self._top, "ls-tree", "-z", sha, "--", birth.path)
            meta, _, _ = row.partition("\t")
            if meta:
                mode, kind, blob = meta.split()
                if kind == "blob" and mode[:3] == birth.mode[:3] and blob == index.blob(birth):
                    return birth
            return None
        side = FileHistory(self._top, self.prefix)
        side.advance(1, [Change("A", [old.path], after=(old.mode, old.blob))])
        for i, (_, changes) in enumerate(self._file_steps(f"{fork}..{sha}"), start=2):
            side.advance(i, changes)
        return side.descendant(0)

    @staticmethod
    def _attestation_pieces(a) -> dict:
        return pieces_from_values(a.values, f"{a.filename} attestation [{a.index}]", "attestation")

    def _attestation(self, a, where: str, seq: int, problems: list, warnings: list, at: int,
                     new: bool = False) -> Checked | str | None:
        """NEW: an AI review that the change under check adds."""
        if not a.commit:
            return self._content_target(a, where, seq, problems, warnings, at, new)
        from .config import SELF
        if a.commit == SELF and at >= self.newest:
            if a.path is not None and not (a.path in self.head_files if self.snapshot else present(self.root, a.path)):
                if self.declared is None:  # the PR check already diagnoses this with a remedy
                    problems.append(f"{where}: {a.path} does not exist")
                return None
            return Checked(self._attestation_pieces(a), seq, at, CHANGE, a.path)
        sha = self._by_ordinal.get(at) if a.commit == SELF else self._resolve(a.commit)
        if sha is None or sha not in self.order:
            problems.append(f"{where}: {a.commit} isn't a commit of the default branch's history (the merge or "
                            "squash commit of a pull request, or a commit made there directly)")
            return None
        if a.path is not None and a.path not in self.commit_names(sha):
            if a.commit == SELF:
                return "gone"  # a landed self of a file its landing didn't change
            problems.append(f"{where}: names {a.path}, a file that commit didn't change: an entry with commit and "
                            f"path names a file the commit {sha[:12]} changed, by its name in that commit")
            return None
        return Checked(self._attestation_pieces(a), seq, at, sha, a.path)

    def commit_names(self, sha: str) -> set[str]:
        """Project paths the commit changed and still has, in their commit-time spelling."""
        return self._files().touched.get(self.order.get(sha), set())

    def commit_targets(self, sha: str, name: str | None = None) -> set[str]:
        """Current names of a commit review's targets, including excluded paths and overrides."""
        if sha not in self.order:
            return set()
        index = self._files()
        if self._owned_paths is None:
            from .project import ALWAYS_SKIPPED, list_files
            self._owned_paths = {}
            paths = ((p for p, entry in index.current.items() if p.startswith(self.prefix) and entry.mode != "160000")
                     if self.snapshot else (self.prefix + p for p in list_files(self.root)))
            names = []
            for full in paths:
                path = full[len(self.prefix):]
                if path in ALWAYS_SKIPPED or self.config.in_review_dir(path):
                    continue
                if (not self._preview_removed and path not in self.base_blobs
                        and self.changes.get(path, (None,))[0] is None):
                    continue  # entirely pending: no landed origins
                names.append(path)
            for path, origins in zip(names, self._map_files(self.line_origins, names)):
                self._target_origins[path] = origins
                current = index.current.get(self.prefix + path)
                for origin in set(origins):
                    if origin[0] != "landed" or origin[1] is None or not origin[2].startswith(self.prefix):
                        continue
                    owner, original = origin[1:3]
                    if current is not None and current.sequence in index.moves_in and (
                            self.order[owner] < index.versions[current.sequence][0].at):
                        continue  # this file left the project before arriving under its current name
                    self._owned_paths.setdefault(owner, {}).setdefault(original[len(self.prefix):], set()).add(path)
        if sha not in self._target_paths:
            by_name = dict(self._owned_paths.get(sha, {}))
            for original in self.commit_names(sha) - by_name.keys():
                # With no surviving origins, still check policy at the paired file, if it survives.
                snapshot = index.position(self.prefix + original, self.order[sha])
                current = index.descendant(snapshot.sequence)
                if current is not None and not self.config.in_review_dir(current.path[len(self.prefix):]):
                    by_name[original] = {current.path[len(self.prefix):]}
            self._target_paths[sha] = by_name
        by_name = self._target_paths[sha]
        return by_name.get(name, set()) if name is not None else set().union(*by_name.values())

    # ------------------------------------------------------------ records that cover no line any more
    def _touched(self) -> set[str]:
        """The commits that own a line of the files resolved so far: only the owner's declaration counts for a line
        (a commit inside a merged pull request declares nothing), so a correction of another commit covers none."""
        return {o[1] for origins in self.origins.values() for o in origins if o[1]}

    def _covers_any(self, target: Checked, *, held: bool = False) -> bool:
        for path in self._review_targets(target):
            if path is None:
                return any(self._covers(target, o) for origins in self.origins.values() for o in origins)
            origins = self.origins.get(path, ())
            if held and self._held(path):
                if target.scope is None:
                    return True  # a content claim can survive a temporary override or exclusion
                origins = self._target_origins.get(path, ())
            if any(self._covers(target, o) for o in origins):
                return True
        return False

    def review_entries(self) -> list[dict]:
        """Whether each attestation reaches a reported line, even when another review wins."""
        targets = {id(a): target for a, target in self.attestation_keys}
        return [dict(file=a.filename, entry=a.index, path=a.path, commit=a.commit, blob=a.blob,
                     report=a.values.get(REPORT), covers_lines=id(a) in targets and self._covers_any(targets[id(a)]))
                for a in self.config.attestations + self.config.review_attestations]

    def dead_records(self) -> list:
        """Valid reviews and corrections that cover no line, including in files hidden from reports."""
        touched = self._touched()
        out = list(self.gone)
        out += [a for a, target in self.attestation_keys if not self._covers_any(target, held=True)]
        for entry in self.config.commits:
            sha = self._resolve(entry.commit)
            if sha is not None and sha in self.corrections and not self._commit_covers(sha, touched):
                out.append(entry)
        return out

    def _commit_covers(self, sha: str, touched: set[str]) -> bool:
        return sha in touched or any(self._held(p) for p in self.commit_targets(sha))

    def covers_lines(self, entry, name: str, at: int | None = None) -> bool:
        """Whether a removed entry still covers a line."""
        if hasattr(entry, "blob"):
            if at is None:
                from .config import FILENAME
                at = 0 if name == FILENAME else self._review_order([entry]).get(name, self.newest)
            got = self._attestation(entry, f"{name} [[attestations]] entry {entry.index}", -1, [], [], at)
            if not isinstance(got, Checked):
                return False
            # A removed entry was absent from the candidate's evidence reads.
            if got.evidence is not None and got.evidence not in self._evidence:
                self._evidence[got.evidence] = self._read_evidence(got.evidence)
            return self._covers_any(got, held=True)
        sha = self._resolve(entry.commit)
        return sha is not None and sha in self.order and self._commit_covers(sha, self._touched())

    def _held(self, path: str) -> bool:
        """Whether a file's lines aren't resolved from history now, but would be again: an excluded file, or one under
        an annotation with precedence = "override". A record of it can't be told dead, and keeps its levels for when
        that changes."""
        if any(matches(p, path) for p in self.config.exclude):
            return True
        annotation = self.config.match(path)
        return annotation is not None and annotation.precedence == "override"

    def is_dead(self, attestations: list, name: str) -> bool:
        """Whether every entry of a record file that isn't loaded (one a change deletes) covers no
        line: then deleting it changes no level. One recorded up to [history] ai-reviews-since counts for nothing."""
        # the place it was recorded at, as loading orders it (a record moved with the folder keeps its place): it decides
        # which file an entry of a file's content names (0.45.0), so the deletion check and gc read it alike
        at = self._review_order(list(attestations) or [None]).get(name) if self.base else None
        if self.ai_since is not None and at is not None and at <= self.ai_since:
            return True
        return not any(self.covers_lines(a, name, at) for a in attestations)

    def _review_record(self, a, where: str, target: Checked | None) -> None:
        """Check each new AI entry, including ones with no covered lines."""
        from .config import SELF
        from .pullrequest import review_problems

        piece = self._attestation_pieces(a).get(2)
        errors = review_problems(self.root, piece, a.values.get(FINDINGS),
                                 self._new_reports() if piece is not None and piece.report is not None else set())
        self.problems.extend(f"{where}: {error}" for error in errors)
        if piece is None:
            return
        piece = piece.reviewing()  # a path among its names is reported already
        owner = (self.declared or {}) if a.commit == SELF else {}
        claim = combine([owner.get(0), None, piece])
        if a.commit == SELF or target is None:
            paths = {a.path}
        elif target.scope not in (None, CHANGE) and target.path is None:
            paths = set()
            for name in self.commit_names(target.scope):
                paths.update(self.commit_targets(target.scope, name) or {None})
        else:
            paths = self._review_targets(target)
        rules = self.gate_rules()
        for path in sorted(paths or {None}, key=lambda p: p or ""):
            for error in judge(claim, rules, path, scope="review", axes={2}):
                self.problems.append(f"{where}: {error}")

    def _new_reports(self) -> set[str]:
        """The files that can be the report of a new review (from the top of the repository): those the change's
        commits add or modify, without the ones that move with the review folder. Read once for all entries."""
        if self._reports is None:
            from .pullrequest import committed_change_files
            changed = committed_change_files(self.root, self.base)
            if self.snapshot and self.base:
                from .review_history import branch_folder_moves, changes_between, folder_at
                old = folder_at(self.root, self.base)
                new = self.config.review_dir if self.config.history.enabled else ""
                if old != new:
                    moves = branch_folder_moves(self.root, self.base, self.proposal_topic or self.head, old, new,
                                                changes_between(self.root, self.base, self.head))
                    changed -= {self.prefix + path for path in moves.values()}
            self._reports = changed
        return self._reports

    def _recorded_order(self, own: list, records: list) -> list[tuple]:
        """(attestation, whether it hasn't landed yet, the ordinal it is ordered by) of the entries of
        SIGNOFF.toml (OWN) and of the record files of the review folder (RECORDS), in the order they
        were recorded: by the commit that recorded each, those that haven't landed last. On a tie (the same commit),
        SIGNOFF.toml first, then the record files by path, each in the order of its entries. The entries of
        SIGNOFF.toml record a person's review only (0.30.0), whose level counts whenever it was recorded: they are
        listed first."""
        late = self.newest
        rows = [(0, 0, "", a.index, a) for a in own]
        added = self._review_order(records)
        rows += [(added.get(a.filename, late), 1, a.filename, a.index, a) for a in records]
        rows.sort(key=lambda r: r[:4])
        return [(r[4], r[0] == late, r[0]) for r in rows]

    def _landed_entries(self, late: int) -> list[int]:
        """For the [[commits]] entries of SIGNOFF.toml: 0 for each entry that the default branch's SIGNOFF.toml has
        too (it has landed), else one past the newest commit (the change under check adds it)."""
        entries = self.config.commits
        base = self.base_config()
        landed = base.commits if base is not None else []
        flags, _ = match_in_order(landed, entries)
        return [0 if f else late for f in flags]

    def base_config(self):
        """SIGNOFF.toml as the default branch has it (at self.base), read once; None without one (or an invalid
        one, which that branch's own lint reports)."""
        if self._base_config is False:
            self._base_config = None
            if self.snapshot and self.base:
                from .config import FILENAME, ConfigError, committed_config
                try:
                    self._base_config = committed_config(self.root, self.base)
                except ConfigError as e:
                    raise HistoryError(f"{FILENAME} of the target branch can't be read: {e}") from e
                return self._base_config
            text = (_git(self.root, "show", f"{self.base}:./{self.config.path.name}", check=False)
                    if self.base and self.config.path else None)
            if text is not None:
                from .config import ConfigError, load_text
                try:
                    self._base_config = load_text(text, self.config.path)
                except ConfigError as e:
                    if self._declared_given:
                        # what has landed can't be told: stop (exit code 2)
                        raise HistoryError(f"{self.config.path.name} of the default branch can't be read with this "
                                           f"version of AIsignoff ({e}): correct it there first") from e
        return self._base_config

    def gate_rules(self):
        """The gate's rules for the change under check (gate.load), read once, when a line needs them."""
        if not self.policy:
            return None
        with self._gate_lock:
            if self._gate is False:
                from .gate import GateError, load
                try:
                    # check-pr judges a proposal with its own rules. lint judges the records a branch adds with the
                    # rules of the default branch as it is now, not as the branch forked from it
                    self._gate = load(self.root, self.head if self.snapshot else self.default_tip or self.base)
                except GateError as e:
                    raise HistoryError(str(e)) from e
            return self._gate

    def _review_order(self, entries: list) -> dict[str, int]:
        """Recording ordinals, also for the old names of records removed by the change (the GC check)."""
        if not entries or not self.base:
            return {}
        if self._record_orders is not None:
            return self._record_orders
        from .config import is_record
        from .review_history import branch_folder_moves, changes_between, folder_at, review_steps, tree_paths
        start = self._by_ordinal.get(self.ai_since)
        folder = folder_at(self.root, start) if start else ""
        # All files active at the inclusive cutoff are already reset. Seed their dates so an exact move
        # carries the reset forward; a later addition or activation is recorded at its real date.
        at = ({name: self.ai_since for name in tree_paths(self.root, start, folder) if is_record(name, folder)}
              if start else {})
        for step in review_steps(self.root, self.base, after=start):
            ordinal = self.order[step.sha]
            if step.old != step.folder:
                # A file already there when the folder becomes active is recorded anew. Only an exact move
                # carries forward an earlier date.
                at = {name: ordinal for name in tree_paths(self.root, step.sha, step.folder)
                      if is_record(name, step.folder)} | {target: at[path] for path, target in step.moves.items()
                                                       if path in at and is_record(target, step.folder)}
            else:
                for change in step.changes:
                    name = change.paths[0]
                    if is_record(name, step.folder):
                        if change.status == "D":
                            at.pop(name, None)
                        elif change.status == "A":
                            at[name] = ordinal
            folder = step.folder
        if self.head and folder != self.config.review_dir:
            moves = branch_folder_moves(self.root, self.base, self.proposal_topic or self.head,
                                        folder, self.config.review_dir, changes_between(self.root, self.base, self.head))
            at.update({target: at[path] for path, target in moves.items() if path in at})
        self._record_orders = at
        return at

    def _covers(self, attestation: Checked, origin: tuple) -> bool:
        """The caller has already selected the attestation's current target path."""
        if attestation.scope == CHANGE:
            return origin[0] == "pending"
        if attestation.scope is not None:
            return (origin[0] == "landed" and origin[1] == attestation.scope
                    and origin[2].startswith(self.prefix)
                    and (attestation.path is None or origin[2] == self.prefix + attestation.path))
        evidence = attestation.evidence
        return evidence is None or origin in self._evidence[evidence]

    # ------------------------------------------------------------ blame
    def _blame(self, rev: str | None, path: str, first_parent: bool, stop: str | None) -> list[tuple[str, int, bool, str]]:
        return blame(self.root, rev, path, first_parent, stop, self.blame_options, self.prefix)

    @staticmethod
    def _landed_origin(sha: str | None, path: str, line: int | None) -> tuple:
        return ("landed", sha, path, line)

    def _text_origins(self, rows: list[tuple[str, int, bool, str]]) -> list[tuple]:
        return [self._landed_origin(sha, name, line) if not stopped and sha in self.order
                else self._landed_origin(None, name, line) for sha, line, stopped, name in rows]

    def _base_blame(self, path: str) -> list[tuple[str, int, bool, str]]:
        """First-parent blame at the base, reusing earlier first-parent rows where possible."""
        cache = self.cache
        full = self.prefix + path
        if cache is None:
            return self._blame(self.base, path, True, None)
        rows = cache.rows(self.base, full)
        if rows is not None:
            return rows
        start = cache.start
        if start is not None and start != self.base:
            rows = self._through_cache(self._blame(self.base, path, True, start), start)
        if rows is None:
            rows = self._blame(self.base, path, True, None)
        cache.record(full, rows)
        return rows

    def _through_cache(self, recent: list, start: str) -> list | None:
        """Fill in the origins of rows that reached the cached commit."""
        out = []
        for row in recent:
            sha, line, stopped, name = row
            if not stopped:
                out.append(row)
                continue
            if sha != start:
                return None
            before = self.cache.rows(start, name)
            if before is None or not 0 < line <= len(before):
                return None
            out.append(before[line - 1])
        return out

    def _writers(self, path: str, lines: int) -> list[str | None]:
        """For a file with lines that aren't on the default branch yet: the commit of the change
        that wrote each line (None: not committed, or not a line of the change)."""
        if not self.pending or path not in self.head_files:
            return [None] * lines
        rows = self._blame(self.head if self.snapshot else None, path, False, self.base)
        if len(rows) != lines:
            return [None] * lines
        return [sha if not stopped and sha in self.pending else None for sha, _, stopped, _ in rows]

    def _unit_origin(self, path: str) -> tuple:
        """Binary and empty files and symlinks are one unit: the commit that last changed the file."""
        old, removed, added = self.changes.get(path, (path if path in self.base_blobs else None, [], []))
        if old is None or removed or added:
            writer = None
            if self.pending and not _git(self.root, "status", "--porcelain", "--", path, check=False):
                writer = (_git(self.root, "log", "-1", "--format=%H", "HEAD", f"^{self.base}", "--", path,
                               check=False) or "").strip() or None
            return ("pending", writer)
        snapshot = self._files().position(self.prefix + old, self.newest - 1)
        if snapshot is None:
            return self._landed_origin(None, self.prefix + old, None)
        at, name = snapshot.unit_owner
        return self._landed_origin(self._by_ordinal.get(at), name, None)

    def _is_symlink(self, path: str) -> bool:
        if self.snapshot:
            return self._head_modes.get(path) == "120000"
        return (self.root / fs_name(path)).is_symlink()

    def _is_unit(self, path: str) -> bool:
        if self._is_symlink(path):
            return True
        data = self._stored(path)
        return not data or b"\x00" in data[:BINARY_PROBE]

    def _of_file(self, path: str) -> list[Checked]:
        """The attestations of a file, in the order they were recorded: its own, and the attestations
        of commits that name no file."""
        own, every = self.attestations.get(path, []), self.attestations.get(None, [])
        if not every:
            return own
        return sorted(own + every, key=lambda a: a.seq)

    def _stored(self, path: str) -> bytes:
        """A file's content as git stores it, which blame and diff read: the work tree's bytes, except for
        a file that git converts (working-tree-encoding, or a filter such as Git LFS) and that is as on the
        default branch, whose blob is read (UTF-16 text has NUL bytes in the work tree; an LFS file is its
        pointer in git). A converted file that a change edits, adds or renames is read from HEAD's blob when
        the work tree is as committed (a pull request's CI run), else from the work tree."""
        if self.snapshot:
            data = _git_bytes(self.root, "cat-file", "blob", self.head_files[path])
            if data is None:
                raise HistoryError(f"can't read the committed file {printable(path)}")
            return data
        if path in self.converted:
            blob = None
            if path not in self.changes and path in self.base_blobs:
                blob = self.base_blobs[path]
            elif path in self.head_files and not _git(self.root, "status", "--porcelain", "--", path, check=False):
                blob = self.head_files[path]  # a change that is committed, as in a pull request's CI run
            content = _git_bytes(self.root, "cat-file", "blob", blob) if blob else None
            if content is not None:
                return content
        try:
            return (self.root / fs_name(path)).read_bytes()
        except OSError:
            return b""

    def _converted(self) -> set[str]:
        """The files of the default branch and of HEAD that git converts between the work tree and the repository."""
        paths = sorted(set(self.base_blobs) | set(self.head_files))
        if not paths:
            return set()
        out = _git_bytes(self.root, "check-attr", "-z", "--stdin", "filter", "working-tree-encoding",
                         stdin="\0".join(paths).encode("utf-8", "surrogateescape") + b"\0")
        fields = (out or b"").decode("utf-8", "surrogateescape").split("\0")
        return {fields[k] for k in range(0, len(fields) - 2, 3)  # path, attribute, value
                if fields[k + 2] not in ("unspecified", "unset")}

    def line_origins(self, path: str) -> list[tuple]:
        """Where each line of a file comes from: ("landed", ...) as in _landed_origin, or ("pending", the commit of the
        change that wrote it, or None) for a line that isn't on the default branch."""
        if self._is_symlink(path):  # one unit, as git sees it (never read what it points to)
            return [self._unit_origin(path)]
        data = self._stored(path)
        if not data or b"\x00" in data[:BINARY_PROBE]:
            return [self._unit_origin(path)]
        lines = data.count(b"\n") + (not data.endswith(b"\n"))
        old, removed, added = self.changes.get(path, (path if path in self.base_blobs else None, [], []))
        if self._candidate and path in self.changes:
            # A CI preview has the landing's first parent. Ask git to pair its lines directly.
            rows = self._blame(self.head, path, True, None)
            if len(rows) == lines:
                return [("pending", sha) if not stopped and sha == self.head else origin
                        for (sha, _, stopped, _), origin in zip(rows, self._text_origins(rows))]
        if old is None:
            # Git can give a second destination the origins of a file deleted from the base even
            # though the whole-tree diff paired the rename with the first destination only.
            if (self._preview_removed and path in self.head_files
                    and not _git(self.root, "status", "--porcelain", "--", path)):
                rows = self._blame(self.head, path, True, self.base)
                if len(rows) == lines:
                    # one blame for each deleted file that lines come from, not for each of those lines
                    sources = dict.fromkeys(name for sha, _, stopped, name in rows
                                            if stopped and sha == self.base and name in self._preview_removed)
                    base_rows = {name: self._text_origins(self._base_blame(name[len(self.prefix):]))
                                 for name in sources}
                    surviving = [base_rows[name][n - 1] if name in base_rows and stopped and sha == self.base
                                 and 0 < n <= len(base_rows[name]) else None for sha, n, stopped, name in rows]
                    if any(o is not None for o in surviving):
                        return self._pending_origins(path, lines, surviving) if None in surviving else surviving
            return self._pending_origins(path, lines, [None] * lines)
        base = self._text_origins(self._base_blame(old))
        new, gone = set(added), set(removed)
        out: list[tuple | None] = []
        at = 1  # the line of the default branch's file that the next unchanged line is
        for n in range(1, lines + 1):
            if n in new:
                out.append(None)
                continue
            while at in gone:
                at += 1
            out.append(base[at - 1] if at <= len(base) else None)
            at += 1
        if None in out:
            out = self._pending_origins(path, lines, out)
        return out

    def _pending_origins(self, path: str, lines: int, out: list) -> list[tuple]:
        """The origins of the lines (None in out) that aren't on the default branch: ("pending",
        the commit of the change that wrote it)."""
        writers = self._writers(path, lines)
        return [o if o is not None else ("pending", writers[n]) for n, o in enumerate(out)]

    # ------------------------------------------------------------ resolution
    def resolve_lines(self, path: str, fallback: Declaration) -> list[Part]:
        """The parts of a file: runs of lines that share one combined declaration."""
        fb = {i: Piece(fallback.get(level), fallback.get(names), fallback.source, "file", tuple(fallback.problems))
              for i, (level, names) in enumerate(AXES) if fallback.get(level) is not None}
        if 2 in fb and fallback.findings:
            fb[2] = replace(fb[2], findings=fallback.findings)
        attestations = self._of_file(path)
        keys: list[tuple] = []
        memo: dict[tuple, tuple] = {}
        origins = self._target_origins.pop(path, None)
        if origins is None:
            origins = self.line_origins(path)
        self.origins[path] = set(origins)  # which records cover a line: see dead_records
        late = self.newest  # where the records stand that the change under check adds
        for origin in origins:
            covering = [a for a in attestations if self._covers(a, origin)]
            # Origins that differ only by line number or original path have the same declaration
            # when the same records cover them.
            kind, sha = origin[:2]
            key = (kind, sha, tuple(a.seq for a in covering))
            if key not in memo:
                pieces, advisory = self._line_pieces(kind, sha, covering, fb)
                # new declarations are checked as at the gate. "all": the line is new; "review": only reviews of it
                # are new (record files of landed lines). Each new review is checked on its own too, whether or not it
                # gives the line's highest level (on a line of the change: its "self" records); the rest of a landed
                # line's declaration is history, which the gate doesn't judge
                reviews = tuple(a.pieces[2] for a in covering if a.at >= late and 2 in a.pieces)
                gate = "all" if origin[0] == "pending" else "review" if reviews else False
                own = None
                if gate == "all" and not advisory and self.declared is not None:
                    # the gate judges what the change declares (contract 6.7): its description's generation and human
                    # review, and its own reviews of the line (A0 without one). A review recorded earlier of the same
                    # content, or a person's attestation, counts in the record after the merge, not at the gate
                    own = self._combine(self.declared, [{2: r} for r in reviews], {}, None, "the change")
                memo[key] = (pieces, advisory, gate, reviews, own)
            keys.append(memo[key])

        parts: dict[tuple, Part] = {}
        checked: dict[tuple, tuple] = {}  # (pieces, advisory, gate, reviews, own) -> the key of its part
        previous = None
        for n, origin_key in enumerate(keys, start=1):
            key = checked.get(origin_key)
            if key is None:
                pieces, advisory, gate, reviews, own = origin_key
                d = combine(pieces)
                rules = self.gate_rules() if gate and not advisory else None
                errors = validate(d)
                if own is not None:
                    errors += [e for e in judge(combine(own), rules, path, qualify_review=False) if e not in errors]
                if gate == "review":
                    for review in reviews:
                        # Give each later entry the writers of the particular lines it covers.
                        new = replace(d, ai=review.level, ai_reviewed_by=review.reviewing().names, findings=review.findings,
                                      problems=review.problems)
                        errors += [e for e in judge(new, rules, path, "review", axes={2}) if e not in errors]
                missing = {f"missing {level}" for (level, _), p in zip(AXES, pieces) if p is not None and p.kind == "required"}
                errors = [e for e in errors if e not in missing]
                # lines of the same declaration and the same errors are one part, gate or not
                key = checked[origin_key] = (pieces, advisory, tuple(errors))
                if key not in parts:
                    parts[key] = Part(d, errors, 0, [], tuple(p.kind if p else None for p in pieces), advisory)
            part = parts[key]
            part.lines += 1
            if key == previous:
                part.runs[-1][1] = n
            else:
                part.runs.append([n, n])
            previous = key
        return sorted(parts.values(), key=lambda p: p.runs[0][0])

    def _line_pieces(self, kind: str, sha: str | None, covering: list[Checked],
                     fb: dict[int, Piece]) -> tuple[tuple, bool]:
        """One piece per axis for a line's owner and its covering records, and whether it is advisory."""
        attested, ats = [a.pieces for a in covering], [a.at for a in covering]
        if kind == "landed":
            if sha is None:
                return self._combine({}, attested, fb, None, "", ats=ats), False
            owner = self.commit_pieces(sha)
            required = None
            if self.config.history.undeclared == "error":
                required = 'required by [history] undeclared = "error"'
            elif self.since is not None and self.order.get(sha, self.since + 1) > self.since:
                required = "required by [history] require-trailers-since"
            self._note_owner(sha, bool(owner), required is not None)
            who, advice = self.describe(sha), ""
            if owner and len(owner) < len(AXES) and sha in self.corrections and not self._trailers.get(sha):
                # the commit says nothing: the entry is all there is, and it doesn't declare the commit
                who = f"the [[commits]] entry for {who}"
                advice = ("; give both levels there (generation and human review), or raise a review on its own "
                          "with 'aisignoff attest', which needs no declaration of the rest")
            pieces = self._combine(owner, attested, fb, required, who, advice=advice, ats=ats)
            self._note_unfilled(sha, pieces)
            return pieces, False
        # a line that isn't on the default branch yet
        writer = sha
        own = self.commit_pieces(writer) if writer and len(self.parents.get(writer, [])) <= 1 else {}
        if self.declared is not None:
            # the pull request's description will be the message of the commit that lands it, and declares
            # all its lines: a commit of its branch that says a higher generation is an error of the change
            who = "the declaration of this change"
            required = "required for a pull request into the default branch"
            return self._combine(self.declared, attested, fb, required, who, ats=ats), False
        # nothing declares the change yet: what its commits say is shown, and fails nothing: their generation only, the
        # reviews are what the pull request will declare
        own = {i: replace(p, kind="branch") for i, p in own.items() if i == 0}
        return self._combine(own, attested, fb, None, self.describe(writer) if writer else "this change",
                             waiting=True, ats=ats), True  # waiting for its pull request: shown, failing nothing (5.8)

    def _combine(self, owner: dict[int, Piece], attested: list[dict[int, Piece]],
                 fb: dict[int, Piece], required: str | None, who: str, waiting: bool = False, advice: str = "",
                 ats: list[int] | None = None) -> tuple:
        """One piece per axis from a line's owner (the commit that landed it, whose declaration is the only
        one of its lines: the commits of a merged branch declare nothing) and the attestations that cover it
        (reviews only; ATS: the ordinal of the commit that recorded each). Generation: the owner's. Reviews: the
        highest of the owner's (or, when the file level declares the line, the file level's) and the attestations',
        the later one on a tie; for the AI review, the reviews one commit recorded are recorded at once, so on a tie
        within that commit the names are all of theirs. An axis that nothing gives is missing when the owner declares
        another one, an error when a declaration is required, and the file-level declaration's otherwise."""
        problems = tuple(dict.fromkeys(x for p in owner.values() for x in p.problems))
        ats = ats if ats is not None else list(range(len(attested)))
        out: list[Piece | None] = []
        for i, (level, _) in enumerate(AXES):
            best = None
            given = [(n, pieces[i]) for n, pieces in enumerate(attested) if i in pieces]
            if i == 0:
                if i in owner:
                    best = owner[i]
            else:
                mine = owner.get(i)
                # the owner's first: its AI review is A0, which every review of the folder raises
                found = ([("owner", mine)] if mine is not None else []) + given
                if given and not owner and not required and i in fb:
                    # the file level declares the line: an attestation raises its review, never lowers it
                    found = [("file", fb[i])] + found
                if found:
                    n, best = max(enumerate(found), key=lambda t: (_level_value(t[1][1].level), t[0]))[1]
                    if i == 2 and n != "owner" and n != "file":
                        # the reviews that the same commit recorded at that level: recorded at once, so all their
                        # names, in the order of their record files and entries (an order of display only)
                        same = [p for k, p in given if ats[k] == ats[n] and _level_value(p.level) ==
                                _level_value(best.level)]
                        if len(same) > 1:
                            best = replace(best, names=tuple(dict.fromkeys(x for p in same for x in p.names)))
            if best is not None:
                best = replace(best, problems=tuple(dict.fromkeys(best.problems + problems)))
            elif owner:
                text = (f"{who} leaves {level} to the pull request" if waiting else
                        f"{who} declares levels, but no {level} (nor does an attestation){advice}")
                best = Piece(None, (), who, "required", problems + (Problem(text, level),))
            elif required:
                best = Piece(None, (), who, "required", (Problem(f"{who} declares no {level} ({required})", level),))
            else:
                best = fb.get(i)
            out.append(best)
        if out[2] is not None and out[2].level is not None:
            # the findings level (1.0, contract 5.5): of the independent AI reviews (A1-A3) of the line that gave
            # findings, in the order they were recorded (the attestations that cover it, each a review of content
            # that already had the line, oldest first; an owner's or a file level's AI review is A0, which gives none),
            # the anchor is the last commit that recorded one of the highest level: the reviews one commit records
            # are recorded at once. The line's findings are the most severe of every such review recorded by that
            # commit or a later one: a review clears a finding only when it is at least as deep as the one before,
            # and any later one can raise it. Without such a review the line is F-
            findings = None
            gave = [(ats[k], pieces[2]) for k, pieces in enumerate(attested)
                    if pieces.get(2) is not None and pieces[2].level in FINDINGS_REVIEWS and pieces[2].findings]
            if gave:
                top = max(_level_value(p.level) for _, p in gave)
                anchor = max(at for at, p in gave if _level_value(p.level) == top)
                findings = worst_findings([p.findings for at, p in reversed(gave) if at >= anchor])
            if findings != out[2].findings:
                out[2] = replace(out[2], findings=findings)
        return tuple(out)


def _level_value(level: str | None) -> int:
    """For comparing review levels: an invalid level (or nothing) below any level."""
    return int(level[1]) if level and re.fullmatch(r"[GHA][0-3]", level) else -1
