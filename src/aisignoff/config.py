"""Reading SIGNOFF.toml.

Format::

    version = 4
    exclude = ["docs/build/**"]          # optional: files that need no declaration

    [[annotations]]
    path = "**"                          # one pattern or a list of patterns
    precedence = "closest"               # optional: "closest" (default) or "override"
    AI-Generation = "G0"
    Human-Review = "H2"
    Reviewed-by = "Jane Doe"             # string or list of strings; the AI review is A0 here, never declared

    [history]                            # optional: line-level declarations from git history
    enabled = true
    default-branch = "main"              # optional: the branch whose commits own the lines
    undeclared = "baseline"              # optional: "error" if every commit there must declare its lines
    require-trailers-since = "<full hash>"  # optional: commits after this one must declare their lines

    [[commits]]                          # corrects or adds the declaration of a commit
    commit = "<full commit hash>"        # every stored commit hash is a full one (40 or 64 hex digits)
    Human-Review = "H2"
    Reviewed-by = "Jane Doe"

    [[attestations]]                     # re-declares a file as of the content that was checked
    path = "src/solver.py"
    blob = "<git blob hash of the checked content>"
    Human-Review = "H2"
    Reviewed-by = "Jane Doe"

    [[attestations]]                     # or the lines one commit landed (and still has)
    commit = "<full commit hash>"
    path = "src/solver.py"               # optional with commit: all its files
    Human-Review = "H1"
    Reviewed-by = "Jane Doe"

    [review]
    dir = "reviews"                      # optional: the review folder (default reviews)

SIGNOFF.toml is the file a person signs off: the rules, the annotations, a person's reviews and
the corrections of a commit. The review folder holds the AI reviews: their reports, the evidence
of A3, and record files (*.toml) with [[attestations]] tables that give an AI review (A1-A3) and
its findings, nothing else; an entry there may name commit = "self", the commit that adds its file (the review of
a change, added to it before the merge), with the path of one file and its blob as reviewed, which the check before the
merge compares and history never reads. It needs no declaration, and a change may only add files to it (or delete a
record file that no longer covers any line).
"""
from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__
from .globbing import compile_glob, matches
from .model import (AI_REVIEWED, AIR, ASSISTED, AXES, FINDINGS, GEN, KEYS, LEVELS, LIST_KEYS, NO_FINDINGS, REPORT,
                    SEVERITIES, Declaration, canonical_key, findings_value, valid_findings)

FILENAME = "SIGNOFF.toml"
VERSION = 4
REVIEW_DIR = "reviews"  # the default review folder ([review] dir)
REVIEW_KEYS = ("dir",)
# keys of earlier releases: refused like every unknown key, but named as removed rather than as a typo
REMOVED = {"policy": "0.29", "merge-method": "0.29", "recheck": "0.30"}
PRECEDENCES = ("closest", "override")
HISTORY_KEYS = ("enabled", "require-trailers-since", "ai-reviews-since", "ignore-revs-file", "ignore-whitespace",
                "default-branch", "undeclared")
UNDECLARED = ("baseline", "error")
_HEX = set("0123456789abcdef")
# commit = "self" in a record file: the commit of the default branch's first-parent history that adds the file (a pull
# request's merge or squash commit; before the merge, the change under check)
SELF = "self"


class ConfigError(Exception):
    pass


@dataclass
class Annotation:
    index: int  # 1-based position in the file
    paths: tuple[str, ...]
    precedence: str
    values: dict
    filename: str = FILENAME

    def matches(self, path: str) -> bool:
        return any(matches(p, path) for p in self.paths)

    def declaration(self) -> Declaration:
        return Declaration.from_mapping(self.values, source=f"{self.filename} [{self.index}]")


@dataclass
class HistorySettings:
    """The [history] table: line-level declarations from git history."""

    enabled: bool = False
    require_trailers_since: str | None = None
    ai_reviews_since: str | None = None  # AI reviews recorded up to this commit count for nothing (A0, F-)
    ignore_revs_file: str | None = None  # default: .git-blame-ignore-revs if it exists
    ignore_whitespace: bool = True  # git blame -w
    default_branch: str | None = None  # default: origin's default branch, else main or master
    undeclared: str = "baseline"  # lines of a commit that declares nothing: the file-level declaration, or an error


@dataclass
class CommitEntry:
    """A [[commits]] entry: declares (or corrects) the levels of one commit."""

    index: int
    commit: str
    values: dict
    filename: str = FILENAME


@dataclass
class Attestation:
    """An [[attestations]] entry: one file re-declared as of the content (git blob) that was checked,
    or (commit) the lines one commit of the default branch landed and that are still there, in one
    file (path) or in all of them (path None)."""

    index: int
    path: str | None
    blob: str | None
    values: dict
    filename: str = FILENAME
    commit: str | None = None


@dataclass
class Config:
    path: Path | None
    annotations: list[Annotation] = field(default_factory=list)
    exclude: tuple[str, ...] = ()
    history: HistorySettings = field(default_factory=HistorySettings)
    commits: list[CommitEntry] = field(default_factory=list)
    attestations: list[Attestation] = field(default_factory=list)
    review_dir: str = REVIEW_DIR  # the review folder, relative to the project root
    # the [[attestations]] of the record files in the review folder, by path
    review_attestations: list[Attestation] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # for the reader, never a failure
    # load(committed=True): the record files of the work tree that can't be read, which the check before the merge
    # reads as committed instead (cli._committed_records); every other command stops on them
    unread_records: list[str] = field(default_factory=list)
    # version = 3: AI review levels here, and in commit messages are of the scale before version 4

    def is_excluded(self, path: str) -> bool:
        return self.in_review_dir(path) or any(matches(p, path) for p in self.exclude)

    def in_review_dir(self, path: str) -> bool:
        """Whether a path (relative to the project root) is in the review folder: reviews are
        records about the content, not content, so they need no declaration."""
        return bool(self.review_dir) and path.startswith(self.review_dir + "/")

    def is_record_file(self, path: str) -> bool:
        """Whether a path (relative to the project root) is a record file: a .toml file directly in
        the review folder. Files in its subfolders (an A3 review's evidence) are never read."""
        return self.in_review_dir(path) and path.endswith(".toml") and "/" not in path[len(self.review_dir) + 1:]

    def all_attestations(self) -> list[Attestation]:
        """The attestations of SIGNOFF.toml, then those of the review folder."""
        return self.attestations + self.review_attestations

    def match(self, path: str) -> Annotation | None:
        """The last annotation that matches wins (same rule as REUSE.toml)."""
        found = None
        for a in self.annotations:
            if a.matches(path):
                found = a
        return found


def _str_list(value, what: str) -> tuple[str, ...]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"{what} must be a string or a list of strings")
    return tuple(value)


def config_path(root: Path) -> Path:
    return root / FILENAME


def read_toml(root: Path) -> dict | None:
    path = config_path(root)
    if path.is_symlink():
        # the file a person signs off is the repository's own: through a link, a file outside it (which git doesn't
        # track) would decide the levels
        raise ConfigError(f"{path.name} is a symbolic link: it must be a regular file of the repository")
    if not path.exists():
        return None
    try:
        return tomllib.loads(path.read_text(encoding="utf-8").removeprefix("\ufeff"))  # a BOM is no content
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path.name}: invalid TOML: {e}") from e
    except UnicodeDecodeError as e:
        raise ConfigError(f"{path.name}: not UTF-8 text, as TOML must be: {e}") from e
    except OSError as e:
        raise ConfigError(f"{path.name} can't be read: {e.strerror or e}") from e


def committed_config(root: Path, rev: str = "HEAD") -> Config | None:
    """Load a checked-out revision's configuration without consulting the index or work tree."""
    from .history import _git, _git_bytes
    entry = _git(root, "ls-tree", "-z", rev, "--", FILENAME)
    if not entry:
        return None
    mode, _, blob = entry.partition("\t")[0].split()
    path = config_path(root) if rev == "HEAD" else Path(f"{FILENAME} on {rev}")
    if not mode.startswith("100"):
        raise ConfigError(f"{path.name} must be a regular file of the repository")
    data = _git_bytes(root, "cat-file", "blob", blob)
    if data is None:
        raise ConfigError(f"can't read the committed {path.name}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ConfigError(f"{path.name}: not UTF-8 text, as TOML must be: {e}") from e
    return load_text(text, path)


def load(root: Path, committed: bool = False, *, snapshot: bool = False) -> Config:
    """Load the configuration and records. A binding lint reads the configuration at HEAD."""
    if snapshot:
        return committed_config(root) or Config(path=None)
    data = read_toml(root)
    if data is None:
        return Config(path=None)
    config = parse(data, config_path(root))
    if config.history.enabled:
        config.review_attestations = load_review_records(root, config, config.unread_records if committed else None)
    return config


def load_review_records(root: Path, config: Config, unread: list[str] | None = None) -> list[Attestation]:
    """The [[attestations]] of the record files in the review folder, by path: its *.toml files.
    Those of its subfolders are evidence (the test project of an A3 review, a config), never read:
    one that looks like a record file is noted, since it counts for nothing there."""
    from .history import fs_name, git_name
    # the folder's name as the file system takes it, the names found there as git gives them: the same files and
    # names in every locale
    folder = root / fs_name(config.review_dir) if config.review_dir else None
    if folder is None:
        return []
    # the folder and its records are files of their own: through a symbolic link, a change outside the
    # add-only folder could rewrite what it holds
    for part in [folder, *folder.relative_to(root).parents][:-1]:
        if (root / part if not part.is_absolute() else part).is_symlink():
            raise ConfigError(f"the review folder {config.review_dir}/ is (inside) a symbolic link, "
                              f"{git_name((root / part).relative_to(root).as_posix())}: it must be a folder of the repository, "
                              "so that a change outside it can't rewrite the reviews it keeps")
    if not folder.is_dir():
        return []
    tracked = _not_ignored(root, folder)
    out = []
    for file in sorted(folder.rglob("*.toml")):
        name = git_name(file.relative_to(root).as_posix())
        if tracked is not None and name not in tracked:
            continue  # ignored by git: a file of this machine only, which no other run sees
        if file.parent == folder and file.is_symlink():
            raise ConfigError(f"{name} is a symbolic link: a record file must be a file of its own, so that a "
                              "change outside the review folder can't rewrite the review it records")
        if not file.is_file():
            continue
        if file.parent != folder:
            try:
                data = tomllib.loads(file.read_text(encoding="utf-8").removeprefix("\ufeff"))
            except (UnicodeDecodeError, tomllib.TOMLDecodeError, OSError):
                continue
            if "attestations" in data:
                config.notes.append(f"{name} is in a subfolder of the review folder, so it isn't read as a record "
                                    f"file: record files go directly into {config.review_dir}/")
            continue
        try:
            try:
                data = file.read_bytes()
            except OSError as e:
                raise ConfigError(f"{name} can't be read: {e.strerror or e}") from e
            out += read_record_file(data, name, root)
        except ConfigError as e:
            if unread is None:
                raise
            unread.append(str(e))  # UNREAD: the caller reads the committed records and decides
    return out


def committed_review_records(root: Path, config: Config, *, strict: bool = False) -> tuple[list[Attestation], list[str]]:
    """For the check before the merge, which works on commits: the [[attestations]] of the record files of the review
    folder as HEAD has them, and the record files of the work tree that aren't committed as they are (untracked, or
    with changes in the work tree or the index, a deletion included), which are read as committed."""
    from .history import _git, _git_bytes, git_name
    if not config.review_dir:
        return [], []
    folder = f"./{config.review_dir}/"
    out: list[Attestation] = []
    listed = _git(root, "ls-tree", "-z", "HEAD", "--", folder, check=strict)
    for row in (listed or "").split("\0"):
        meta, _, name = row.partition("\t")
        parts = meta.split()
        name = git_name(name) if name else name
        if len(parts) != 3 or not config.is_record_file(name):
            continue
        if parts[0] == "120000":
            raise ConfigError(f"{name} is a symbolic link: a record file must be a file of its own, so that a "
                              "change outside the review folder can't rewrite the review it records")
        data = _git_bytes(root, "cat-file", "blob", parts[2])
        if parts[1] == "blob":
            if data is None:
                raise ConfigError(f"can't read the committed review record {name}")
            out += read_record_file(data, name, root)
    for parent in (Path(config.review_dir), *Path(config.review_dir).parents[:-1]):
        entry = _git(root, "ls-tree", "HEAD", "--", parent.as_posix(), check=strict)
        if entry and entry.startswith("120000"):
            raise ConfigError(f"the review folder {config.review_dir}/ is (inside) a symbolic link: "
                              "it must be a folder of the repository")
    head = listed is not None
    differ: set[str] = set()
    for args in (("diff", "--name-only", "-z", "--no-renames", "--relative", "HEAD", "--", folder),
                 ("diff", "--cached", "--name-only", "-z", "--no-renames", "--relative", "HEAD", "--", folder),
                 ("ls-files", "-z", "--others", "--exclude-standard", "--", folder)):
        if head or args[0] == "ls-files":
            differ |= {git_name(f) for f in (_git(root, *args, check=False) or "").split("\0") if f}
    if not head:
        differ |= {a.filename for a in config.review_attestations}
    return out, sorted(f for f in differ if config.is_record_file(f))


def _not_ignored(root: Path, folder: Path) -> set[str] | None:
    """The files below FOLDER that git doesn't ignore, by their path from ROOT; None: no git repository here."""
    import subprocess
    try:
        from .history import git_env
        r = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                            "--full-name", "--", str(folder.relative_to(root))], capture_output=True, env=git_env())
    except OSError:
        return None
    if r.returncode != 0:
        return None
    top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-prefix"], capture_output=True, text=True,
                         encoding="utf-8", errors="surrogateescape", env=git_env())
    prefix = top.stdout.rstrip("\n") if top.returncode == 0 else ""  # a folder's name may start with a space
    names = r.stdout.decode("utf-8", "surrogateescape").split("\0")
    return {n[len(prefix):] for n in names if n and n.startswith(prefix)}


RECORD_VERSION = 1  # the format of the record files of the review folder


def read_record_file(data: bytes, name: str, root: Path | None = None) -> list[Attestation]:
    """A record file from its bytes: the one reading of whether it can be read, for the loader and for the check
    before the merge, which lets a change delete a landed record file that can't be read."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ConfigError(f"{name}: not UTF-8 text, as TOML must be: {e}") from e
    return parse_record_file(text, name, root)


def parse_record_file(text: str, name: str, root: Path | None = None) -> list[Attestation]:
    """A record file of the review folder: [[attestations]] tables, each an independent AI review
    (A1-A3) with its names and findings, never another axis. A person's review and the corrections
    of a commit go into SIGNOFF.toml."""
    try:
        text.encode("utf-8")
        data = tomllib.loads(text.removeprefix("\ufeff"))
    except UnicodeEncodeError as e:
        raise ConfigError(f"{name}: not UTF-8 text, as TOML must be: {e}") from e
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{name}: invalid TOML: {e}") from e
    _refuse_nul(data, name)
    if "requires-aisignoff" in data:
        raise ConfigError(f"{name}: requires-aisignoff goes at the top of {FILENAME}, not into a record file, which "
                          "holds [[attestations]] tables only")
    if "version" in data:
        # the format of a record file, optional (a file without it is version 1): record files are add-only and never
        # rewritten, so a later format must be told from this one by the file itself
        v = data.pop("version")
        if not isinstance(v, int) or isinstance(v, bool) or v < 1:
            raise ConfigError(f"{name}: 'version' must be 1 (the format of record files)")
        if v > RECORD_VERSION:
            raise ConfigError(f"{name}: record file version {v} is of a newer aisignoff ({__version__} reads version "
                              f"{RECORD_VERSION}); upgrade aisignoff")
    if set(data) - {"attestations"}:
        raise ConfigError(f"{name}: unknown key(s) {', '.join(sorted(set(data) - {'attestations'}))} ({NEWER}, "
                          f"{__version__}): a record file in the review folder holds [[attestations]] tables only "
                          f"(a [[commits]] entry is a person's correction: it goes into {FILENAME})")
    entries = _attestations(data, name, root=root)
    if not entries:
        raise ConfigError(f"{name}: a record file in the review folder needs [[attestations]] tables")
    for a in entries:
        where = f"{name} [[attestations]] entry {a.index}"
        other = set(a.values) - {AIR, AI_REVIEWED, REPORT, FINDINGS}
        if other:
            raise ConfigError(f"{where}: a record file in the review folder records an AI review, so it "
                              f"gives {AIR}, {AI_REVIEWED}, {REPORT} and {FINDINGS} only, not {', '.join(sorted(other))} "
                              f"(a person's review goes into {FILENAME})")
        if a.values.get(AIR) not in ("A1", "A2", "A3"):
            raise ConfigError(f"{where}: {AIR} must be A1, A2 or A3 (an independent AI review)")
        if not [n for n in a.values.get(AI_REVIEWED, []) if any(c.isalnum() for c in n)]:
            # required of every entry, whatever it covers: a record names its reviewer (contract 4.4.2)
            raise ConfigError(f"{where}: {AI_REVIEWED} is required: the reviewing model, and how it reviewed")
    return entries


def load_text(text: str, path: Path) -> Config:
    """A SIGNOFF.toml given as text, such as the one of another commit (path names it in errors)."""
    try:
        text.encode("utf-8")  # Text from Git may contain surrogate-escaped bytes.
        data = tomllib.loads(text.removeprefix("\ufeff"))
    except UnicodeEncodeError as e:
        raise ConfigError(f"{path.name}: not UTF-8 text, as TOML must be: {e}") from e
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path.name}: invalid TOML: {e}") from e
    return parse(data, path)


REQUIRES = "requires-aisignoff"
TOP_KEYS = ("version", REQUIRES, "exclude", "annotations", "history", "commits", "attestations", "review")
NEWER = "a typo, or a key of a newer aisignoff than this one"


def _refuse_unknown(unknown: set, where: str, known=None) -> None:
    """Every key is one this version must understand: an unknown one is a typo or a key of a newer
    aisignoff, and ignoring it would work out other levels than the file says."""
    removed = sorted(k for k in unknown if k in REMOVED)
    if removed:
        raise ConfigError(f"{where}: {', '.join(repr(k) for k in removed)} was removed in aisignoff "
                          f"{REMOVED[removed[0]]}: delete it (see 'Upgrading' in the documentation)")
    if unknown:
        allowed = f"; this version knows {', '.join(known)}" if known else ""
        raise ConfigError(f"{where}: unknown key(s) {', '.join(sorted(unknown))} ({NEWER}, {__version__}{allowed})")


def _version_tuple(text: str) -> tuple[int, ...] | None:
    m = re.fullmatch(r"(\d+)\.(\d+)(?:\.(\d+))?", text.strip())
    return tuple(int(g or 0) for g in m.groups()) if m else None


def _check_required_version(required, name: str) -> None:
    """requires-aisignoff = "1.2": the oldest aisignoff that understands this file."""
    if required is None:
        return
    # MAJOR.MINOR or MAJOR.MINOR.PATCH, each 0 or a number without leading zeros, in ASCII digits and nothing around
    # them (contract 4.2.3): "01.2" or " 1.2" could be read as 1.2 or as a typo, so it is neither
    m = re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:\.(0|[1-9][0-9]*))?", required, re.ASCII) \
        if isinstance(required, str) else None
    if m is None:
        raise ConfigError(f"{name}: '{REQUIRES}' must be a version such as \"1.2\" or \"1.2.3\" (numbers without "
                          "leading zeros, nothing else)")
    want = tuple(int(g or 0) for g in m.groups())
    have = _version_tuple(re.split(r"[^\d.]", __version__, maxsplit=1)[0].rstrip("."))
    if have is not None and have < want:
        raise ConfigError(f"{name} needs aisignoff {required} or later ({REQUIRES}), and this is {__version__}: "
                          "upgrade aisignoff, or pin the release the repository's workflows use")


def _refuse_nul(value, name: str, where: str = "") -> None:
    """No string of the file, key or value, holds a NUL: it can't be in a path, a branch name or a hash, and a name
    needs none. One check for every key, so that no value reaches git or the file system with one."""
    if isinstance(value, dict):
        for k, v in value.items():
            at = f"{where}.{k}" if where else k
            if "\0" in k:
                raise ConfigError(f"{name}: the key {at!r} holds a NUL character, which no key or value may hold")
            _refuse_nul(v, name, at)
    elif isinstance(value, list):
        for i, v in enumerate(value, start=1):
            _refuse_nul(v, name, f"{where}[{i}]")
    elif isinstance(value, str) and "\0" in value:
        raise ConfigError(f"{name}: '{where}' holds a NUL character, which no key or value may hold")


def _folder(review_dir, where):
    if not isinstance(review_dir, str) or review_dir.startswith(("/", "../")) or any(c in review_dir for c in "*?") \
            or ".." in review_dir.split("/"):
        raise ConfigError(f"{where}: 'dir' must be a folder inside the project (no glob), or \"\" for none")
    folder = folder_name(review_dir)
    if review_dir and not folder:
        raise ConfigError(f"{where}: 'dir' = {review_dir!r} {ROOT_FOLDER}")
    return folder


ROOT_FOLDER = ("is the project root, which can't be the review folder: name a folder inside it, such as \"reviews\", "
               "or \"\" for none")


def folder_name(review_dir: str) -> str:
    """One spelling for every consumer: "docs/./reviews/" and "docs//reviews" are the folder docs/reviews, as the file
    system and git name its files. Empty for the project root ("././"), which is no way to write "no folder"."""
    return "/".join(p for p in review_dir.split("/") if p not in ("", "."))


def parse(data: dict, path: Path) -> Config:
    name = path.name
    _refuse_nul(data, name)
    root = path.parent if path.is_absolute() else None  # the repository, to name the full hash of an abbreviation

    version = data.get("version")
    if type(version) is int and 0 < version < VERSION:
        raise ConfigError(f"{name} says version = {version}, an earlier format that this release no longer reads: "
                          "see 'Upgrading' in the documentation")
    if type(version) is int and version > VERSION:
        raise ConfigError(f"{name} says version = {version}, a format of a newer aisignoff than this one "
                          f"({__version__}), which reads version {VERSION}: upgrade aisignoff, or "
                          "pin the release the repository's workflows use")
    if type(version) is not int or version != VERSION:
        raise ConfigError(f"{name}: 'version = {VERSION}' is required")
    _check_required_version(data.get(REQUIRES), name)  # first: a newer key is then explained by it
    _refuse_unknown(set(data) - set(TOP_KEYS), name)
    exclude = _str_list(data.get("exclude", []), f"{name}: 'exclude'")
    for p in exclude:
        compile_glob(p)

    history = _parse_history(data.get("history"), name, root)
    annotations = []
    raw = data.get("annotations", [])
    if not isinstance(raw, list) or not all(isinstance(t, dict) for t in raw):
        raise ConfigError(f"{name}: use [[annotations]] tables")
    for i, table in enumerate(raw, start=1):
        where = f"{name} annotation [{i}]"
        if "path" not in table:
            raise ConfigError(f"{where}: 'path' is required")
        paths = _str_list(table["path"], f"{where}: 'path'")
        if not paths or any(p == "" for p in paths):
            raise ConfigError(f"{where}: 'path' must not be empty")
        precedence = table.get("precedence", "closest")
        if precedence not in PRECEDENCES:
            raise ConfigError(f"{where}: precedence must be 'closest' or 'override'")
        values = _parse_values(table, ("path", "precedence"), where)
        if history.enabled:
            # with [history], an AI review comes from a pull request's description (checked by the gate) or a record
            # file: an annotation is the fallback for generation and human review, its AI review is A0
            _no_ai_review(values, where, name)
            values[AIR] = "A0"
        annotations.append(Annotation(index=i, paths=paths, precedence=precedence, values=values, filename=name))
    review = data.get("review", {})
    if not isinstance(review, dict):
        raise ConfigError(f"{name}: use a [review] table")
    review_dir = review.get("dir", REVIEW_DIR)
    review_dir = _folder(review_dir, f"{name} [review]")
    _refuse_unknown(set(review) - set(REVIEW_KEYS), f"{name} [review]")
    if not history.enabled:
        # without [history], SIGNOFF.toml declares files, never commits or lines (static declarations)
        for table in ("commits", "attestations"):
            if table in data:
                raise ConfigError(f"{name}: [[{table}]] needs [history] (line-level declarations from git history); "
                                  "without it, files are declared by their [[annotations]] alone")
    commits = _commits(data, name, root)
    attestations = _attestations(data, name, signoff=True, root=root)
    for a in attestations:
        where = f"{name} [[attestations]] entry {a.index}"
        if {GEN, ASSISTED} & set(a.values):
            raise ConfigError(f"{where}: an attestation records a review; correct the generation of a commit with a "
                              "[[commits]] entry")
    notes: list[str] = []
    return Config(path=path, annotations=annotations, exclude=exclude, history=history,
                  commits=commits, attestations=attestations, notes=notes,
                  review_dir=review_dir)


def _commits(data: dict, name: str, root: Path | None = None) -> list[CommitEntry]:
    out = []
    for i, table in enumerate(_tables(data, "commits", name), start=1):
        where = f"{name} [[commits]] entry {i}"
        commit = table.get("commit")
        if commit == SELF:
            raise ConfigError(f"{where}: commit = \"{SELF}\" is for the record files of the review folder only: a "
                              "[[commits]] entry names its commit by its full hash")
        _check_full_hash(commit, f"{where}: 'commit'", root)
        values = _parse_values(table, ("commit",), where)
        _no_ai_review(values, where, name)
        _check_axes(values, where)
        out.append(CommitEntry(index=i, commit=commit.lower(), values=values, filename=name))
    return out


def _attestations(data: dict, name: str, signoff: bool = False, root: Path | None = None) -> list[Attestation]:
    """The [[attestations]] tables of a file: each a file as of its checked content (path and
    blob), or the lines one commit landed (commit, and optionally the path of one file). In a record
    file, commit = "self" names the commit that adds the file; with a path, it may give the blob of that file as
    reviewed (the check before the merge requires it of the entries a change adds)."""
    out = []
    for i, table in enumerate(_tables(data, "attestations", name), start=1):
        where = f"{name} [[attestations]] entry {i}"
        apath, blob, commit = table.get("path"), table.get("blob"), table.get("commit")
        if commit == SELF and signoff:
            raise ConfigError(f"{where}: commit = \"{SELF}\" is for the record files of the review folder only (the "
                              "review of the change that adds the file): name a commit by its full hash")
        if commit == SELF and blob is not None and apath is None:
            raise ConfigError(f"{where}: commit = \"{SELF}\" with 'blob' names the content of one file as it was "
                              "reviewed: give its 'path' too")
        if commit not in (None, SELF) and blob is not None:
            raise ConfigError(f"{where}: give 'blob' (the whole file, as of the checked content) or 'commit' "
                              "(the lines that commit landed), not both")
        if blob is None and commit is None:
            raise ConfigError(f"{where}: give 'blob' (the whole file, as of the checked content) or 'commit' "
                              "(the lines that commit landed)")
        if apath is not None or blob is not None:
            if not isinstance(apath, str) or not apath or any(c in apath for c in "*?"):
                raise ConfigError(f"{where}: 'path' must be the path of one file (no glob)")
            apath = apath.removeprefix("./")
            if apath.startswith("/") or any(part in ("", ".", "..") for part in apath.split("/")):
                # an absolute path, '..', a folder ('src/') or an empty segment: never a file of the project, and a
                # hash of something outside it
                raise ConfigError(f"{where}: 'path' must be the path of one file, relative to the project root "
                                  "(no leading or trailing '/', no '.', '..' or empty segments)")
        if blob is not None and not is_full_hash(blob):
            raise ConfigError(f"{where}: 'blob' must be the full git blob hash of the checked content")
        if commit is not None and commit != SELF:
            _check_full_hash(commit, f"{where}: 'commit'", root)
        # a record file holds an AI review only: its unknown-key message names the keys it may have
        values = _parse_values(table, ("path", "blob", "commit"), where,
                               None if signoff else ("path", "blob", "commit", AIR, AI_REVIEWED, REPORT, FINDINGS))
        if signoff:
            _no_ai_review(values, where, name)
        _check_axes(values, where)
        out.append(Attestation(index=i, path=apath, blob=blob.lower() if blob else None, values=values,
                               filename=name, commit=commit.lower() if commit and commit != SELF else commit))
    return out


def is_full_hash(s) -> bool:
    """Whether S is a full object name: 40 hex digits, or 64 in a SHA-256 repository. Which of the two the repository
    has is checked where the hash is bound to it (history.check_hash_widths)."""
    return isinstance(s, str) and len(s) in (40, 64) and set(s.lower()) <= _HEX


def _check_full_hash(value, what: str, root: Path | None) -> None:
    """A stored commit hash is a full one: an abbreviation names a commit only as long as no other object of the clone
    shares its digits, so the same file could give other levels in another clone (or later in this one)."""
    if is_full_hash(value):
        return
    if not isinstance(value, str) or not value or not set(value.lower()) <= _HEX:
        raise ConfigError(f"{what} must be the full hash of a commit (40 hex digits, or 64 in a SHA-256 repository)")
    found = full_name_of(root, value) if root is not None and 4 <= len(value) < 64 else None
    raise ConfigError(f"{what} = \"{value}\" is abbreviated: a full commit hash is required (40 hex digits, or 64 in "
                      f"a SHA-256 repository); 'git rev-parse {value}' prints it"
                      + (f": here that is {found}" if found else ""))


def wrong_width(root: Path, value: str, width: int) -> str:
    """What is wrong with a stored hash whose length isn't the WIDTH of the full object names of the repository."""
    if len(value) > width:
        return f"{value} has {len(value)} hex digits, but a full hash of this repository has {width}"
    found = full_name_of(root, value)
    return (f"{value} is abbreviated: a full hash is required ({width} hex digits in this repository); "
            f"'git rev-parse {value}' prints it" + (f": here that is {found}" if found else ""))


def full_name_of(root: Path, abbreviation: str) -> str | None:
    """The full hash of the one commit git resolves ABBREVIATION to, for a message; None if none or several."""
    import subprocess
    from .history import git_env
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{abbreviation}^{{commit}}"],
                           capture_output=True, text=True, env=git_env())
    except OSError:
        return None
    out = r.stdout.strip()
    return out if r.returncode == 0 and is_full_hash(out) and out.startswith(abbreviation.lower()) else None


def _tables(data: dict, key: str, name: str) -> list:
    raw = data.get(key, [])
    if not isinstance(raw, list) or not all(isinstance(t, dict) for t in raw):
        raise ConfigError(f"{name}: use [[{key}]] tables")
    return raw


def _parse_values(table: dict, skip: tuple, where: str, allowed: tuple | None = None) -> dict:
    """The declaration keys of a table, validated (level values, string lists). ALLOWED: the keys an unknown key's
    message names (default: SKIP and every declaration key)."""
    values = {}
    for k, v in table.items():
        if k in skip:
            continue
        key = canonical_key(k, (*KEYS, FINDINGS, REPORT))
        if key == REPORT and (allowed is None or REPORT not in allowed):
            raise ConfigError(f"{where}: {REPORT} goes into the entry of an AI review in a record file of the review "
                              "folder, nowhere else")
        if key is None:
            raise ConfigError(f"{where}: unknown key '{k}' ({NEWER}, {__version__}; allowed: "
                              f"{', '.join(allowed or (*skip, *KEYS, FINDINGS))})")
        if key in values:
            raise ConfigError(f"{where}: '{key}' is given more than once")
        if key == FINDINGS:
            if not isinstance(v, str) or not valid_findings(v):
                raise ConfigError(f"{where}: invalid {FINDINGS} {v!r} (use {NO_FINDINGS}, {', '.join(SEVERITIES)})")
            values[key] = findings_value(v)
        elif key == REPORT:
            if not isinstance(v, str) or not v.strip():
                raise ConfigError(f"{where}: '{k}' must be one string: the path of the review's report in the "
                                  "repository, or its URL")
            values[key] = v
        elif key in LIST_KEYS:
            values[key] = _str_list(v, f"{where}: '{k}'")
        else:
            if not isinstance(v, str):
                raise ConfigError(f"{where}: '{k}' must be a string")
            if v not in LEVELS[key]:
                raise ConfigError(f"{where}: invalid {key} '{v}' (use {', '.join(LEVELS[key])})")
            values[key] = v
    return values


def _no_ai_review(values: dict, where: str, name: str) -> None:
    """With [history], SIGNOFF.toml is a person's file: it never declares an AI review, also not A0 (0.31.0). Its AI
    axis is A0; an AI review comes only from a record file of the review folder (0.37.0), as a person's review never
    goes into a record file."""
    given = [k for k in (AIR, AI_REVIEWED, FINDINGS) if k in values]
    if given:
        raise ConfigError(f"{where}: with [history], {name} never declares an AI review (aisignoff 0.31): delete "
                          f"{', '.join(given)} (the AI review here is A0). An AI review is recorded in a record file of "
                          "the review folder ('aisignoff attest -a ...')")


def _check_axes(values: dict, where: str) -> None:
    """[[commits]] and [[attestations]] declare whole axes: a level, and names only next to their level."""
    if not any(level in values for level, _ in AXES):
        raise ConfigError(f"{where}: declare at least one level ({', '.join(level for level, _ in AXES)})")
    for level, names in AXES:
        if names in values and level not in values:
            raise ConfigError(f"{where}: {names} without {level}")
    if FINDINGS in values and AIR not in values:
        raise ConfigError(f"{where}: {FINDINGS} without {AIR}")


def _parse_history(table, name: str, root: Path | None = None) -> HistorySettings:
    if table is None:
        return HistorySettings()
    where = f"{name} [history]"
    if not isinstance(table, dict):
        raise ConfigError(f"{where} must be a table")
    if "review-dir-at" in table:
        raise ConfigError(f"{where}: 'review-dir-at' was removed; see the migration guide before resetting AI reviews")
    _refuse_unknown(set(table) - set(HISTORY_KEYS), where, HISTORY_KEYS)
    enabled = table.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ConfigError(f"{where}: 'enabled' must be true or false")
    since, ai_since = table.get("require-trailers-since"), table.get("ai-reviews-since")
    for key, value in (("require-trailers-since", since), ("ai-reviews-since", ai_since)):
        # a commit hash, never a branch or tag: a name that moves would mean another commit after the merge
        if value is not None:
            _check_full_hash(value, f"{where}: '{key}'", root)
    revs = table.get("ignore-revs-file")
    if revs is not None and (not isinstance(revs, str) or not revs or revs.startswith(("/", "\\")) or "\\" in revs
                             or ".." in revs.split("/") or re.match(r"[A-Za-z]:", revs)
                             or not any(part not in ("", ".") for part in revs.split("/"))):
        # its lines are read and named in messages: only a file of the project, never one elsewhere on the machine
        raise ConfigError(f"{where}: 'ignore-revs-file' must be a relative path inside the project (no '..')")
    whitespace = table.get("ignore-whitespace", True)
    if not isinstance(whitespace, bool):
        raise ConfigError(f"{where}: 'ignore-whitespace' must be true or false")
    branch = table.get("default-branch")
    if branch is not None and (not isinstance(branch, str) or not branch.strip() or branch.startswith("-")):
        raise ConfigError(f"{where}: 'default-branch' must be the name of a branch")
    undeclared = table.get("undeclared", "baseline")
    if undeclared not in UNDECLARED:
        raise ConfigError(f"{where}: 'undeclared' must be one of {', '.join(UNDECLARED)}")
    since, ai_since = (v.lower() if v else v for v in (since, ai_since))
    return HistorySettings(enabled=enabled, require_trailers_since=since, ai_reviews_since=ai_since, ignore_revs_file=revs,
                           ignore_whitespace=whitespace, default_branch=branch,
                           undeclared=undeclared)
