"""The check of a pull request before it is merged (lint --declare-from, --base): what its description
declares must be complete on its own, the rules of the branch it goes into apply, and it can't change
those rules itself.

These rules apply to the check before the merge only. How landed commits are read is unchanged, so
existing history keeps its levels."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import FILENAME, Config, load_text
from .model import AI_REVIEWED

_RESPONSIBLE = re.compile(r"^\s*Responsible person:\s*@?([A-Za-z0-9][A-Za-z0-9-]*(?:\[bot\])?)\s*$", re.I)


def is_bot(login: str) -> bool:
    """A GitHub App or bot account, such as github-actions[bot] or dependabot[bot] (also with an e-mail address
    after it, as in a commit's author)."""
    return re.sub(r"\s*<[^<>]*>\s*$", "", login).strip().lower().endswith("[bot]")


def responsible_person(text: str) -> str | None:
    """The login on a "Responsible person: @login" line outside code blocks and comments."""
    from .history import _prose_lines
    for line in _prose_lines(text):
        m = _RESPONSIBLE.match(line)
        if m:
            return m.group(1)
    return None


def reviewer(text: str, author: str) -> tuple[str, list[str], list[str]]:
    """Who the human review of a ticked template is by: the pull request's author, or for a pull
    request opened by a bot, the "Responsible person" it names. Returns (name, problems, notes)."""
    named = responsible_person(text)
    if author and is_bot(author):
        if named is None:
            return author, [f"the pull request was opened by the bot account {author}, which can't take "
                            "responsibility: add a line \"Responsible person: @login\" naming the human who does"], []
        if is_bot(named):
            return author, [f"the responsible person {named} is a bot account; name a human"], []
        return named, [], []
    if named and author and named.lower() != author.lower():
        return author, [], [f"\"Responsible person: @{named}\" is only read for pull requests opened by bots; "
                            f"the responsible human is the author, {author}"]
    return author, [], []


@dataclass
class BaseRules:
    """SIGNOFF.toml of the branch a pull request goes into, and how the pull request changes it."""

    config: Config | None  # None: that branch has no SIGNOFF.toml
    changed: list[str] = field(default_factory=list)  # protected settings the pull request changes
    ignore_revs: str | None = None  # the blame ignore file, when the pull request changes its entries


def _show(root: Path, rev: str, name: str) -> str | None:
    """A file of commit REV, relative to ROOT (which may be a subfolder of the repository)."""
    from .history import _git
    return _git(root, "show", f"{rev}:./{name}", check=False)


def _read(path: Path) -> str | None:
    if path.is_symlink():
        return None  # never followed: lint refuses a linked blame ignore file
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _revs(text: str | None) -> set[str]:
    """The entries of a .git-blame-ignore-revs file, without comments and blank lines."""
    return {line.split("#", 1)[0].strip() for line in (text or "").split("\n")} - {""}


def base_rules(root: Path, base: str, head: Config) -> BaseRules:
    """The rules of the base branch BASE, and which protected settings HEAD's SIGNOFF.toml changes:
    exclude, [history], [review] dir (which decides which files need no declaration and
    which are add-only), the annotations with precedence = "override" (which set their files' levels and findings
    aside), and the entries of .git-blame-ignore-revs (or [history] ignore-revs-file), which
    give lines back to other commits. A repository's first SIGNOFF.toml changes nothing."""
    text = _show(root, base, FILENAME)
    if text is None:
        return BaseRules(None)
    config = load_text(text, Path(f"{FILENAME} on {base}"))
    changed = []
    if set(config.exclude) != set(head.exclude):
        changed.append("exclude")
    if config.history != head.history:
        changed.append("[history]")
    def overrides(c: Config) -> list:
        return [tuple(a.paths) for a in c.annotations if a.precedence == "override"]
    if config.history.enabled and overrides(config) != overrides(head):
        # an override annotation declares its files as a whole, without their commits' and reviews' levels and
        # findings: which files it covers is a person's decision, like exclude
        changed.append('precedence = "override"')
    if config.review_dir != head.review_dir:
        # it leaves its files out like exclude does, and is the folder a change may only add files to
        changed.append("[review] dir")
    ignore, ignored = head.history.ignore_revs_file or ".git-blame-ignore-revs", None
    from .history import _git
    # as resolution reads it: a file git ignores (untracked) counts as none
    visible = bool(_git(root, "ls-files", "--", ignore, check=False)) or \
        bool(_git(root, "ls-files", "--others", "--exclude-standard", "--", ignore, check=False))
    if _revs(_show(root, base, ignore)) != _revs(_read(root / ignore) if visible else None):
        # its entries give lines back to the commits before them: they steer resolution as [history] does
        ignored = ignore
    return BaseRules(config, changed, ignored)


_REPORT_LINK = re.compile(r"https?://[^\s,;()<>]+", re.I)
_REPORT_PATH = re.compile(r"[\w./@+-]*[\w@+-]\.[A-Za-z][\w]*|[\w.@+-]+(?:/[\w.@+-]+)+")
_REPORT_SUFFIXES = (".md", ".txt", ".pdf", ".rst", ".html", ".ipynb", ".tex", ".org", ".adoc")


def change_files(root: Path, base: str | None) -> set[str] | None:
    """The files a change adds or modifies since BASE (paths from the top of the repository): its
    commits, what isn't committed yet and new files that aren't ignored. None: no base is known."""
    from .history import _git
    if not base:
        return None
    changed = _git(root, "diff", "--name-only", "-z", "--no-renames", "--diff-filter=d", base, "--", check=False)
    if changed is None:
        return None
    new = _git(root, "ls-files", "--others", "--exclude-standard", "--full-name", "-z", check=False) or ""
    return {f for f in (changed + "\0" + new).split("\0") if f}


@dataclass
class ReviewFolderChange:
    """What a change does to the review folder: see review_folder_changes."""

    review_only: bool = False  # it only adds files there (and deletes records that cover no line)
    problems: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)  # the files it adds there
    deleted: list[str] = field(default_factory=list)  # the record files it deletes, which cover no line
    moved: list[str] = field(default_factory=list)  # the files it moves with the folder, under their new name
    outside: list[str] = field(default_factory=list)  # the files it adds, modifies or deletes elsewhere


def review_folder_changes(root: Path, base: str | None, review_dir: str, may_delete=None,
                          base_dir: str | None = None) -> ReviewFolderChange:
    """What a change does to the review folder REVIEW_DIR since BASE: whether it only adds files
    there, so that it is a review and declares no lines, and the problems. The folder keeps every
    review as it was recorded: a change may add files to it, never modify, delete or rename one.
    The one exception: may_delete(path) says whether a record file (*.toml) the change deletes
    covers no line any more, so that deleting it changes no level (git history keeps it).
    BASE_DIR: the review folder of the branch the change goes into, when the change moves it: the
    files of both folders are add-only."""
    from .history import _git
    folders = [d for d in dict.fromkeys((review_dir, base_dir)) if d]
    if not base or not folders:
        return ReviewFolderChange()
    # -z: a name is a name, whatever bytes it has (a line separator in a name would split it otherwise)
    out = _git(root, "diff", "--name-status", "-z", "--no-renames", "--relative", base, "--", check=False)
    if out is None:
        return ReviewFolderChange()
    fields = out.split("\0")
    changes = [(fields[k][:1], fields[k + 1]) for k in range(0, len(fields) - 1, 2) if fields[k]]
    new = _git(root, "ls-files", "-z", "--others", "--exclude-standard", check=False) or ""
    changes += [("A", path) for path in new.split("\0") if path]
    def folder(path: str) -> str | None:
        return next((d for d in folders if path.startswith(d + "/")), None)
    inside = [(status, path) for status, path in changes if folder(path)]
    verbs = {"M": "modifies", "D": "deletes", "T": "changes the type of"}
    got = ReviewFolderChange(outside=[path for _, path in changes if not folder(path)])
    added = {path for status, path in inside if status == "A"}

    def moved(path: str) -> bool:
        # the review folder moves ([review] dir, a protected setting): a file of the old folder deleted and added
        # under the same name, with the same content, in the new one keeps its review
        if not (base_dir and review_dir and base_dir != review_dir and path.startswith(base_dir + "/")):
            return False
        target = review_dir + "/" + path[len(base_dir) + 1:]
        if target not in added:
            return False
        old = (_git(root, "rev-parse", "--verify", "--quiet", f"{base}:./{path}", check=False) or "").strip()
        new = (_git(root, "hash-object", "--", target, check=False) or "").strip()
        return bool(old) and old == new

    refused = []
    for status, path in inside:
        if status == "A":
            got.added.append(path)
        elif status == "D" and moved(path):
            got.deleted.append(path)
            got.moved.append(review_dir + "/" + path[len(base_dir) + 1:])
        elif status == "D" and path.endswith(".toml") and may_delete is not None and may_delete(path):
            got.deleted.append(path)
        else:
            refused.append((status, path))
    # a revert of a change that carried its review deletes the record (which may go: it covers no line then) and the
    # report with it (which may not): say how to keep the report
    revert = len(got.deleted) > len(got.moved)  # a record file deleted, not moved with the folder
    for status, path in refused:
        keep = (f" (to revert a reviewed change, keep its report: git checkout {base[:12]} -- {path})"
                if revert and status == "D" else "")
        got.problems.append(f"the change {verbs.get(status, 'changes')} {path}: the review folder ({folder(path)}/) "
                            "keeps every review as it was recorded, so a change may only add files to it. Record "
                            f"a new review in a new file{keep}")
    got.added = [p for p in got.added if p not in got.moved]  # a moved file isn't a new review
    got.review_only = bool(changes) and not got.outside and not got.problems
    return got


def _report_paths(root: Path, item: str) -> list[str]:
    """The paths an item of AI-Reviewed-by names: the whole item when it is a file ("reviews/pull
    7.md"), else its words that look like paths."""
    item = item.strip()
    if item and (root / item).is_file():
        return [item]
    return [m.group(0) for m in _REPORT_PATH.finditer(item)]


def review_problems(root: Path, piece, findings: str | None, changed: set[str] | None = None) -> list[str]:
    """The check before the merge of a pull request that declares A1-A3 (PIECE, its AI review): the
    "AI-Review-Findings:" line FINDINGS, and for A2 and A3 that AI-Reviewed-by names the reviewing
    model and the review's report: a link, or a file inside the repository that the change adds or
    modifies (CHANGED, from change_files; None: any file of the repository). What the report says is
    never read: its form is the repository's business."""
    from .history import _git
    from .model import findings_problems
    level = piece.level if piece else None
    problems = findings_problems(level, findings, required=True)
    if level not in ("A2", "A3"):
        return problems
    items = [i.strip() for n in piece.names for i in n.split(",") if i.strip()]
    if items and (_REPORT_LINK.match(items[0]) or _report_paths(root, items[0]) == [items[0]]
                  and ("/" in items[0] or items[0].lower().endswith(_REPORT_SUFFIXES))):
        problems.append(f"{AI_REVIEWED} names the report, but not the reviewing model before it "
                        "(\"GPT Sol (OpenAI), reviews/pull12.md\")")
    if any(_REPORT_LINK.search(i) for i in items):
        return problems
    top = Path((_git(root, "rev-parse", "--show-toplevel", check=False) or str(root)).strip()).resolve()
    found, outside, old = False, None, None
    paths = [p for i in items for p in _report_paths(root, i)]
    for p in paths:
        full = (root / p).resolve()
        if not full.is_relative_to(top):
            outside = outside or p
            continue
        if not full.is_file():
            continue
        if changed is None or full.relative_to(top).as_posix() in changed:
            found = True
            break
        old = old or p
    if found:
        return problems
    if outside:
        return problems + [f"the review report {outside} is outside the repository: commit this review's report "
                           "with the pull request, or link it"]
    if old:
        return problems + [f"the review report {old} isn't part of this change: it was there before, so it is "
                           "an earlier review's. Commit this review's report with the pull request"]
    named = [p for p in paths if p.lower().endswith(_REPORT_SUFFIXES)]
    if named and changed is None:
        return problems + [f"the review report {named[0]} doesn't exist: commit it, or link it"]
    if named:
        return problems + [f"the review report {named[0]} isn't in this change: commit it with the pull request"]
    where = "a file of the repository" if changed is None else "a file in this change"
    return problems + [f"{level} needs its review report in {AI_REVIEWED}: the path of {where}, or a "
                       "link (after the model: \"GPT Sol (OpenAI), reviews/pull12.md\")"]


def self_review(records: list, own=None):
    """The AI review of a change as a whole: the highest of the "self" entries of the record files it adds (RECORDS),
    the last of them on a tie, in the order records count (by file path, each file's entries in their order); OWN
    (the description's A0) without one. Its reviewer is judged with the description, as its A box was before 0.37.0."""
    from .config import SELF
    from .history import _level_value, pieces_from_values
    best = own
    for a in sorted(records, key=lambda a: (a.filename, a.index)):
        piece = pieces_from_values(a.values, f"{a.filename} attestation [{a.index}]", "declared").get(2) \
            if a.commit == SELF else None
        if piece is not None and (best is None or _level_value(piece.level) >= _level_value(best.level)):
            best = piece
    return best


def describe_target(a) -> str:
    """What a record entry names, for messages."""
    from .config import SELF
    if a.blob:
        return f"{a.path} as of blob {a.blob[:12]}"
    what = "this change" if a.commit == SELF else f"commit {a.commit[:12]}"
    return f"{what} in {a.path}" if a.path else f"{what} in every file"


def same_target(a, b) -> bool:
    """Whether two record entries name the same target: the same commit ("self" or a hash) in a file both name, or
    in every file (an entry without a path covers every file, so it overlaps every entry of its commit); or the same
    content of the same file."""
    if a.blob or b.blob:
        return a.blob == b.blob and a.path == b.path
    return a.commit == b.commit and (a.path is None or b.path is None or a.path == b.path)


def duplicate_records(records: list) -> list[str]:
    """The pairs of record entries that one pull request adds (RECORDS: the entries of every record file it adds)
    and that name the same target: a change attests each target once, so that which of two reviews of one change
    counts never depends on the names of their files. A later pull request may review the same target again."""
    out = []
    for i, a in enumerate(records):
        for b in records[i + 1:]:
            if same_target(a, b):
                out.append(f"{a.filename} [[attestations]] entry {a.index} ({describe_target(a)}) and "
                           f"{b.filename} [[attestations]] entry {b.index} ({describe_target(b)}) review the same "
                           "target: a pull request records one review of each. Keep one; for a further round, remove "
                           "the first with 'aisignoff attest --clear' and commit its removal together with the new "
                           "record")
    return out


def _changed_blobs(root: Path, start: str, rev: str, folder: str | None) -> dict[str, tuple[str, str, str, str]]:
    """path -> (status, new mode, old blob, new blob) of each file outside the review folder that REV changes since
    START (paths relative to ROOT)."""
    from .history import _git
    out = _git(root, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", "--relative", start, rev, "--",
               check=False) or ""
    fields = out.split("\0")
    rows = {}
    for k in range(0, len(fields) - 1, 2):
        meta, path = fields[k], fields[k + 1]
        if not meta.startswith(":"):
            break
        _old_mode, new_mode, old, new, status = meta[1:].split()[:5]
        if folder and path.startswith(folder + "/"):
            continue
        rows[path] = (status[0], new_mode, old, new)
    return rows


def _hunks(root: Path, old: str, new: str) -> tuple:
    """The lines one version of a file removes and adds against another, in order, without where they are (their
    line numbers), so that the same edit of a file the base branch changed elsewhere compares equal."""
    from .history import _git
    out = _git(root, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", old, new, check=False) or ""
    lines = out.split("\n")
    start = next((n for n, line in enumerate(lines) if line.startswith("@@")), None)
    if start is None:
        return ("whole", new)  # binary content, or no hunks to compare: the content itself
    return tuple(line for line in lines[start:] if not line.startswith("@@"))


def _same_change(root: Path, a, b) -> bool:
    """Whether a file's diff against the base is the same at two commits (A, B: rows of _changed_blobs, or None
    where the change doesn't touch the file)."""
    if a is None or b is None:
        return a is b
    if a[:2] != b[:2]:
        return False  # added at one and modified at the other, or another mode
    if a[0] == "D":
        return True  # deleted at both
    if a[3] == b[3] and (a[2] == b[2] or a[0] == "A"):
        return True
    if a[0] == "A":
        return False  # added with other content
    return _hunks(root, a[2], a[3]) == _hunks(root, b[2], b[3])


def _outside_folder(root: Path, rev: str, folder: str | None, parent: str | None = None) -> list[str]:
    """The files outside the review folder that the commit REV changes against PARENT, else against its parent, or
    against nothing for a root commit (paths relative to ROOT)."""
    from .history import _git
    revs = [parent, rev] if parent else ["--root", rev]
    out = _git(root, "diff-tree", "-r", "--no-commit-id", "--name-only", "-z", "--no-renames", "--relative", *revs,
               check=False) or ""
    return [f for f in out.split("\0") if f and not (folder and f.startswith(folder + "/"))]


def _parents(root: Path, rev: str) -> list[str]:
    from .history import _git
    return (_git(root, "rev-list", "--parents", "-n", "1", rev, check=False) or "").split()[1:]


def _has(root: Path, base: str, rev: str) -> bool:
    """Whether the base (the commit BASE) has the commit REV."""
    from .history import _git
    return _git(root, "merge-base", "--is-ancestor", rev, base, check=False) is not None


def change_tip(root: Path, head: str, base: str) -> str:
    """The tip of the change: HEAD, or, when HEAD is a merge whose first parent the base has (the merge preview that a
    pull request's CI run checks out, or the change merged into a copy of the base branch), that merge's second
    parent, the change."""
    parents = _parents(root, head)
    return parents[1] if len(parents) > 1 and _has(root, base, parents[0]) else head


def _diff_moved(root: Path, base: str, merge: str, parents: list[str], folder: str | None) -> list[str]:
    """For a merge from the base branch into the change (MERGE, its PARENTS): the files whose change against the base
    differs before and after it, each diff from its merge base with BASE, compared without line numbers (_same_change).
    None differ when the merge only brings the base's commits; a conflict resolved in a file of the change does."""
    from .history import _git
    def diff(rev: str) -> dict:
        start = (_git(root, "merge-base", rev, base, check=False) or "").strip() or base
        return _changed_blobs(root, start, rev, folder)
    before, after = diff(parents[0]), diff(merge)
    return [f for f in sorted(set(before) | set(after)) if not _same_change(root, before.get(f), after.get(f))]


def _named(files: list[str]) -> str:
    return ", ".join(files[:3]) + (f" and {len(files) - 3} more" if len(files) > 3 else "")


def self_record_problems(root: Path, base: str | None, records: list, review_dir: str | None) -> list[str]:
    """The "self" entries of the record files a change adds (RECORDS) whose review isn't the last commit of the change,
    so that it covers everything: the record names no content, so it is checked against the branch. The change's
    commits are those of its tip (change_tip) that the base doesn't have; the record's commit is the last of them that
    changed the record file. For each record file, the first of two rules that fails:
    1. the record's commit holds the review and nothing else: it is no merge, and changes no file outside the review
       folder against its parent (a record committed with code, a stacked branch squashed in with its record);
    2. nothing but reviews after the review: every commit of the change that isn't the record's commit or one of its
       ancestors changes no file outside the review folder against its first parent. A merge from the base branch
       (its second parent is the base's) is allowed when the change's diff against the base is the same before and
       after it (_diff_moved): it brings only the base's commits.
    A path-limited entry is judged over the whole change: the review is the last thing on the branch, whatever it
    covers. A record file that isn't committed yet is the review of the work tree as it is: nothing to compare. Commits
    only: what isn't committed doesn't count, as with the rest of the check."""
    from .config import SELF
    from .history import _git
    if not base:
        return []
    folder = (review_dir or "").rstrip("/") or None
    out: list[str] = []
    head = (_git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}", check=False) or "").strip()
    if not head:
        return []
    tip = change_tip(root, head, base)
    again = ("Review the change as it is now and record it as the last commit of the branch: 'aisignoff attest "
             "--clear', then 'aisignoff attest --self …', committed together")

    def commit(rev: str) -> str:
        subject = (_git(root, "log", "-1", "--format=%s", rev, check=False) or "").strip()
        return f"{rev[:12]} \"{subject}\""

    for name in dict.fromkeys(a.filename for a in records if a.commit == SELF):
        rev = (_git(root, "log", "-1", "--topo-order", "--format=%H", tip, f"^{base}", "--", name,
                    check=False) or "").strip()
        if not rev:
            continue
        parents = _parents(root, rev)
        if len(parents) > 1:
            out.append(f"{name} was last changed by the merge {commit(rev)}: a review is recorded in a commit of its "
                       f"own, which holds the review and nothing else. {again}")
            continue
        others = _outside_folder(root, rev, folder)
        if others:
            out.append(f"{name} was committed together with {_named(others)} ({commit(rev)}): a review is recorded in "
                       f"a commit of its own, which holds the review and nothing else. {again}")
            continue
        later = []  # (commit, files, from the base branch)
        for c in (_git(root, "rev-list", "--reverse", "--topo-order", tip, f"^{base}", f"^{rev}",
                       check=False) or "").split():
            ps = _parents(root, c)
            if len(ps) == 2 and _has(root, base, ps[1]):
                moved = _diff_moved(root, base, c, ps, folder)
                if moved:
                    later.append((c, moved, True))
                continue
            files = _outside_folder(root, c, folder, ps[0] if len(ps) > 1 else None)
            if files:
                later.append((c, files, False))
        if later:
            c, files, synced = later[0]
            what = (f"the merge from the base branch {commit(c)} after it changes the change's diff in {_named(files)}"
                    if synced else f"{commit(c)} after it changes {_named(files)}")
            n = len(later) - 1
            more = (" (1 more commit after it changes files too)" if n == 1 else
                    f" ({n} more commits after it change files too)" if n else "")
            out.append(f"{name} is the review of the change at {rev[:12]}, and {what}{more}: the review of a change is "
                       f"the last commit of its branch, so that it covers everything. {again}")
    return out


def description_problems(pieces: dict, gate=None) -> list[str]:
    """What is missing from a pull request description, checked on its own: every axis with the names
    its level needs, the built-in rules and the gate's, whether or not the change has lines to declare."""
    from .history import combine
    d = combine([pieces.get(i) for i in range(3)])
    if d.source == "none" and not d.problems:
        return ["it declares nothing: fill in the AI declaration of the template (or \"Key: value\" lines)"]
    from .gate import judge
    return judge(d, gate)
