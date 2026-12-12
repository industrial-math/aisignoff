"""The check of a pull request before it is merged (lint --declare-from, --base): what its description
declares must be complete on its own, the rules of the branch it goes into apply, and it can't change
those rules itself.

These rules apply to the check before the merge only. How landed commits are read is unchanged, so
existing history keeps its levels."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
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
    gate: str | None = None  # "adds", "changes" or "deletes": what the pull request does to the gate file
    gate_text: str | None = None  # the gate file at the change's tip (None: it has none)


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
    give lines back to other commits. With [history], also the gate file (.github/aisignoff-gate.toml, 0.45.0), which
    has one state, the default branch's: from the change's commits, its tip against its merge base with BASE. A
    repository's first SIGNOFF.toml changes nothing."""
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
    gate, gate_text = None, None
    if config.history.enabled:
        from .gate import change_gate_file
        gate, gate_text = change_gate_file(root, base)
    return BaseRules(config, changed, ignored, gate, gate_text)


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


def committed_change_files(root: Path, base: str | None) -> set[str] | None:
    """The files a change's commits add or modify since BASE (paths from the top of the repository), without what
    isn't committed: the check before the merge works on commits (contract 4.4.3). None: no base is known."""
    from .history import _git
    if not base:
        return None
    changed = _git(root, "diff", "--name-only", "-z", "--no-renames", "--diff-filter=d", base, "HEAD", "--",
                   check=False)
    return None if changed is None else {f for f in changed.split("\0") if f}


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
                          base_dir: str | None = None, tip: str = "HEAD") -> ReviewFolderChange:
    """What a change does to the review folder REVIEW_DIR, from BASE (its start) to TIP (its tip, change_tip): commits
    only, as everywhere in the check before the merge, so that what isn't committed changes nothing: whether it only adds files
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
    out = _git(root, "diff", "--name-status", "-z", "--no-renames", "--relative", base, tip, "--", check=False)
    if out is None:
        return ReviewFolderChange()
    fields = out.split("\0")
    changes = [(fields[k][:1], fields[k + 1]) for k in range(0, len(fields) - 1, 2) if fields[k]]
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
        new = (_git(root, "rev-parse", "--verify", "--quiet", f"{tip}:./{target}", check=False) or "").strip()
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
    model and the review's report: a link, or a file inside the repository that the change's commits add or
    modify (CHANGED, from committed_change_files; None: any file of the repository). What the report says is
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
    found, outside, old, loose = False, None, None, None
    paths = [p for i in items for p in _report_paths(root, i)]
    for p in paths:
        full = (root / p).resolve()
        if not full.is_relative_to(top):
            outside = outside or p
            continue
        rel = full.relative_to(top).as_posix()
        if changed is not None and rel in changed:
            found = True  # committed by the change: what the work tree has doesn't count (0.45.0)
            break
        if not full.is_file():
            continue
        if changed is None:
            found = True
            break
        if _git(top, "cat-file", "-e", f"HEAD:{rel}", check=False) is None:
            loose = loose or p
        else:
            old = old or p
    if found:
        return problems
    if outside:
        return problems + [f"the review report {outside} is outside the repository: commit this review's report "
                           "with the pull request, or link it"]
    if loose:
        return problems + [f"the review report {loose} isn't committed: the check before the merge reads the "
                           "change's commits. Commit it with the pull request"]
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


def self_review(records: list, own=None, files=None):
    """The AI review of a change as a whole (0.46.0): the lowest over FILES, the files in which it lands lines, of each
    file's review, the highest of the "self" entries of the record files it adds (RECORDS) that name the file. A file
    without such an entry is A0, and so is a change that lands no line: OWN (the description's A0) is returned then.
    The whole is never more than its least reviewed file, so that a review of one file of two doesn't read as a
    review of the change. Its reviewers are all those of the entries of that level, in the order of the record files'
    paths and their entries, as contract 5.5 names them on a line (the commit that lands the change records them at
    once); its findings are the most severe of all the entries (with_worst_findings), which may be another entry's
    than the reviewers named. FILES None: not known (no history), every file an entry names."""
    from .config import SELF
    from .history import _level_value, pieces_from_values
    found, by_file = [], {}
    for a in sorted(records, key=lambda a: (a.filename, a.index)):
        piece = pieces_from_values(a.values, f"{a.filename} attestation [{a.index}]", "declared").get(2) \
            if a.commit == SELF else None
        if piece is not None:
            found.append(piece)
            by_file.setdefault(a.path, []).append(piece)
    files = set(by_file) - {None} if files is None else set(files)
    if not found or not files:
        return own
    # an entry without a path (refused before the merge, but read by history) names every file
    every = by_file.get(None, [])
    levels = [max((_level_value(p.level) for p in by_file.get(f, []) + every), default=None) for f in sorted(files)]
    if None in levels:
        return own  # a file without an entry: A0
    low = min(levels)
    if own is not None and _level_value(own.level) > low:
        return own
    same = [p for p in found if _level_value(p.level) == low]
    best = replace(same[-1], names=tuple(dict.fromkeys(name for p in same for name in p.names)))
    return with_worst_findings(best, found)


def with_worst_findings(best, pieces: list):
    """BEST, the AI review that a change (or a commit) records, with the most severe findings of all its reviews
    PIECES (contract 5.5: the reviews one commit records are recorded at once, and an entry of a file gives its own
    findings): one file's finding is not lost because the last entry, or a deeper review, found nothing."""
    from .model import FINDINGS_REVIEWS, worst_findings
    given = [p.findings for p in pieces if p.level in FINDINGS_REVIEWS and p.findings]
    if best is None or not given or best.level not in FINDINGS_REVIEWS:
        return best
    return replace(best, findings=worst_findings(given))


def _parents(root: Path, rev: str) -> list[str]:
    from .history import _git
    return (_git(root, "rev-list", "--parents", "-n", "1", rev, check=False) or "").split()[1:]


def change_tip(root: Path, head: str, base: str) -> str:
    """The tip of the change: HEAD, or, when HEAD is a merge whose first parent is the commit BASE (the base the check
    compares with: what --base names, or the default branch's tip), that merge's second parent. That is the merge
    preview a pull request's CI run checks out (with --base HEAD^1). Any other merge at HEAD is the change's own: a
    branch whose head merges another branch is its own tip, so an edit made in that merge is the change's too."""
    from .history import _git
    parents = _parents(root, head)
    if len(parents) < 2:
        return head
    sha = (_git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}", check=False) or "").strip()
    return parents[1] if sha and parents[0] == sha else head


def _entry_at(root: Path, rev: str, path: str) -> tuple[str, str] | None:
    """(mode, object) of the file PATH (relative to ROOT) at the commit REV; None where it has none."""
    from .history import _git
    out = _git(root, "ls-tree", "-z", "--full-name", rev, "--", f"./{path}", check=False) or ""
    for row in out.split("\0"):
        meta, _, name = row.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and name:
            return parts[0], parts[2]
    return None


def self_record_problems(root: Path, base: str | None, records: list, against: str | None = None) -> list[str]:
    """The "self" entries of the record files a change adds (RECORDS) that aren't the review of what the change lands
    now. Each names the file it reviewed (path) and its content as reviewed (blob), and that content must be the file
    at the change's tip (change_tip, with AGAINST, the base commit the check compares with; BASE when not given): a
    push after the review, a fix folded in under the record, a rebase or a merge
    from the base branch that changes the file, each leaves the entry of another state of the file, whatever the shape
    of the branch. An entry of a file the change doesn't change (the same at the merge base and at the tip, or not at
    the tip) reviews nothing of this change. A file the default branch renamed or deleted since is sync_problems'
    (the change takes the default branch in first). Nothing else is checked: not where the record's commit is, nor
    what follows it. Commits only: what isn't committed doesn't count, as with the rest of the check."""
    from .config import SELF
    from .history import _git
    if not base:
        return []
    head = (_git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}", check=False) or "").strip()
    if not head:
        return []
    tip = change_tip(root, head, against or base)
    start = (_git(root, "merge-base", tip, base, check=False) or "").strip() or base
    out: list[str] = []
    for a in records:
        if a.commit != SELF:
            continue
        where = f"{a.filename} entry {a.index}"
        if a.path is None or a.blob is None:
            missing = ("neither 'path' nor 'blob'" if a.path is None and a.blob is None else
                       "no 'path'" if a.path is None else "no 'blob'")
            out.append(f"{where} has {missing}: the review of a change names each file it reviewed and its content "
                       "as reviewed. Delete the entry and record the review with 'aisignoff attest --self', which "
                       "writes one entry per file")
            continue
        now, before = _entry_at(root, tip, a.path), _entry_at(root, start, a.path)
        again = f"'aisignoff attest --self {a.path}'"
        if now is not None and now[0] == "160000":
            out.append(f"{where} names {a.path}, a submodule: it is no file, and a review of a change names files only")
        elif now is None or now == before:
            what = "doesn't have it" if now is None else "doesn't change it"
            out.append(f"{where} reviewed {a.path}, and the change {what}: the entry reviews nothing of this change. "
                       "Delete it ('aisignoff attest --self' removes it when it records the review again)")
        elif now[1] != a.blob:
            out.append(f"{where} reviewed {a.path} as {a.blob[:12]}, and the change has it as {now[1][:12]} now: "
                       f"review it again ({again})")
    return out


def _blob(root: Path, rev: str, path: str) -> str | None:
    from .history import _git
    return (_git(root, "rev-parse", "--verify", "--quiet", f"{rev}:./{path}", check=False) or "").strip() or None


def sync_problems(root: Path, start: str, tip: str, target: str, protected: list[str]) -> list[str]:
    """Where the default branch and a change touch the same thing, the change takes the default branch in first
    (0.46.0): START is the merge base of the change's tip TIP with TARGET, the base commit the check compares with.
    A file that START has, that the change modifies, deletes or renames, and that TARGET doesn't have (the default
    branch renamed or deleted it since) fails: git would land the edit under another name or not at all, so every
    other check would judge a file that doesn't land. And a file of PROTECTED (paths relative to ROOT: the files whose
    content the protected settings live in, as the caller found them changed) that the change changes and the default
    branch changed too since START fails: the check validates the file at the change's tip, so it must be the file
    that lands, and a merge of two edits is neither side's. The answer is the same on the branch and in the merge
    preview: both compare the change's tip with its merge base and with TARGET."""
    from .history import _git
    out: list[str] = []
    # -z and --no-renames: a rename of the change is a deletion of the old name, which the rule covers as a change
    edited = _git(root, "diff", "--name-status", "-z", "--no-renames", "--relative", start, tip, "--", check=False) or ""
    fields = edited.split("\0")
    paths = [fields[k + 1] for k in range(0, len(fields) - 1, 2) if fields[k] and fields[k][:1] != "A"]
    gone = set((_git(root, "diff", "--name-only", "-z", "--no-renames", "--relative", "--diff-filter=D", start,
                     target, "--", check=False) or "").split("\0")) - {""}
    stale = [p for p in paths if p in gone]
    for path in stale:
        out.append(f"the change edits {path}, which the default branch no longer has: it renamed or deleted the file "
                   "since the change started, so the change's edit would land somewhere else or nowhere. Take the "
                   "default branch in (merge or rebase) and check again")
    for path in dict.fromkeys(protected):
        if path in stale:
            continue
        before = _blob(root, start, path)
        if before != _blob(root, tip, path) and before != _blob(root, target, path):
            out.append(f"the change changes {path}, and the default branch changed it too since the change started: "
                       "the check validates the file the change leaves, which a merge of the two wouldn't be. Take "
                       "the default branch in (merge or rebase) and check again")
    return out


def description_problems(pieces: dict, gate=None, lands: bool = True) -> list[str]:
    """What is missing from a pull request description, checked on its own: every axis with the names its level
    needs (the built-in rules), whether or not the change has lines to declare. The gate's rules judge what lands: a
    change that LANDS a line (or unit) has each of them judged with the rules of its own path (in history, and
    _gate_file_problems for a file declared as a whole), so that the last rule that matches a file counts; the
    description as a whole is judged with the rules for "**" only when the change lands none (it only deletes files
    or lines, or only changes files that need no declaration), and then without min-ai, which judges the lines a
    change adds."""
    from .history import combine
    d = combine([pieces.get(i) for i in range(3)])
    if d.source == "none" and not d.problems:
        return ["it declares nothing: fill in the AI declaration of the template (or \"Key: value\" lines)"]
    from .gate import judge, without_min_ai
    from .model import validate
    if gate is not None and lands:
        # the hard rules only, as judge reads them (model names by the ranking where it has one)
        return validate(d, gate=True, words=not gate.models)
    return judge(d, without_min_ai(gate) if gate is not None else None)
