"""The check of a pull request before it is merged (lint --declare-from, --base): what its description
declares must be complete on its own, the rules of the branch it goes into apply, and it can't change
those rules itself.

These rules apply to the check before the merge only. How landed commits are read is unchanged, so
existing history keeps its levels."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from .config import FILENAME, Config, committed_config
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


def ignore_entries(root: Path, rev: str, config: Config | None) -> set[str]:
    """The entries in effect at commit REV, whose SIGNOFF.toml is CONFIG: those of the file it selects, and none
    without [history]."""
    if config is None or not config.history.enabled:
        return set()
    return {e.lower() for e in _revs(_show(root, rev, config.history.ignore_revs_file or ".git-blame-ignore-revs"))}


def base_rules(root: Path, base: str, head: Config, start: str, committed: bool = False) -> BaseRules:
    """The target's policy and protected settings changed by the proposal."""
    from .history import _git

    config = committed_config(root, base)
    if config is None:
        return BaseRules(None)
    changed = []
    if set(config.exclude) != set(head.exclude):
        changed.append("exclude")
    if config.history != head.history:
        changed.append("[history]")
    def overrides(c: Config) -> list:
        return [tuple(a.paths) for a in c.annotations if a.precedence == "override"]
    if config.history.enabled and overrides(config) != overrides(head):
        changed.append('precedence = "override"')
    if config.review_dir != head.review_dir:
        changed.append("[review] dir")
    before_ignore = config.history.ignore_revs_file or ".git-blame-ignore-revs"
    ignore = head.history.ignore_revs_file or ".git-blame-ignore-revs"
    if committed:
        proposed = _show(root, "HEAD", ignore)
    else:
        visible = _git(root, "ls-files", "--", ignore) or _git(root, "ls-files", "--others", "--exclude-standard",
                                                             "--", ignore)
        proposed = _read(root / ignore) if visible else None
    ignored = ignore if _revs(_show(root, base, before_ignore)) != _revs(proposed) else None
    gate, gate_text = None, None
    if config.history.enabled:
        from .gate import FILE
        before, after = _entry_at(root, start, FILE), _entry_at(root, "HEAD", FILE)
        if before != after:
            gate = "adds" if before is None else "deletes" if after is None else "changes"
            gate_text = _git(root, "show", f"HEAD:./{FILE}") if after is not None else None
    return BaseRules(config, changed, ignored, gate, gate_text)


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


def review_folder_changes(root: Path, base: str | None, base_dir: str, may_delete=None,
                          *, topic: str | None = None) -> ReviewFolderChange:
    """Check the branch's committed changes under the base's current folder and any folder it reconfigures."""
    from .review_history import branch_folder_moves, changes_between, folder_at, in_folder
    if not base:
        return ReviewFolderChange()
    start_dir, tip_dir = folder_at(root, base), folder_at(root, "HEAD")
    folders = [base_dir]
    if tip_dir != start_dir:
        folders += [start_dir, tip_dir]
    if not any(folders):
        return ReviewFolderChange()
    raw = changes_between(root, base, "HEAD")
    changes = [(c.status, c.paths[0]) for c in raw]

    def folder(path: str) -> str | None:
        return next((d for d in folders if in_folder(path, d)), None)

    inside = [(status, path) for status, path in changes if folder(path)]
    verbs = {"M": "modifies", "D": "deletes", "T": "changes the type of"}
    got = ReviewFolderChange(outside=[path for _, path in changes if not folder(path)])
    # A preview folds the topic's commits into one transition. Check whether each pair
    # already moved together in one topic commit.
    moves = branch_folder_moves(root, base, topic or "HEAD", start_dir, tip_dir, raw)

    refused = []
    for status, path in inside:
        if status == "A":
            got.added.append(path)
        elif status == "D" and path in moves:
            got.deleted.append(path)
            got.moved.append(moves[path])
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


def maintenance_problems(root: Path, base: str, rules: BaseRules, after: Config, moved: list[str],
                         *, isolate: bool = True) -> list[str]:
    """Changes to resolution or gate settings travel with only their maintenance files."""
    from .gate import FILE
    from .review_history import changes_between, in_folder, overlapping, tree_paths

    before = rules.config
    settings = list(rules.changed)
    allowed: set[str] = set()
    if before is None:
        if after.path is None:
            return []
        settings.append(f"creating {FILENAME}")
    elif after.path is None:
        settings.append(f"removing {FILENAME}")
    elif (
            [(a.paths, a.precedence) for a in before.annotations] !=
            [(a.paths, a.precedence) for a in after.annotations]):
        settings.append("annotation scope")
    if settings:
        allowed.add(FILENAME)
    if rules.ignore_revs or "[history]" in settings or before is None:
        allowed.add(after.history.ignore_revs_file or ".git-blame-ignore-revs")
    if before is not None and "[history]" in settings:
        allowed.add(before.history.ignore_revs_file or ".git-blame-ignore-revs")
    if rules.ignore_revs:
        settings.append(f"entries of {rules.ignore_revs}")
    if rules.gate:
        settings.append(FILE)
        allowed.add(FILE)
    problems = []
    old = before.review_dir if before is not None and (isolate or before.history.enabled) else ""
    new = after.review_dir if isolate or after.history.enabled else ""
    if not isolate and new:
        # A file or link anywhere in the directory chain prevents a genuine active folder.
        for rev in (base, "HEAD"):
            parts = new.split("/")
            for n in range(1, len(parts) + 1):
                path = "/".join(parts[:n])
                entry = _entry_at(root, rev, path)
                if entry is not None and entry[0] != "040000":
                    problems.append(f"the review folder {new}/ is obstructed by {path} at {rev}")
                    break
        for path in (FILE, after.history.ignore_revs_file or ".git-blame-ignore-revs"):
            normalized = "/".join(part for part in path.split("/") if part not in ("", "."))
            if in_folder(normalized, new):
                problems.append(f"the active policy input {normalized} must not be in the review folder {new}/")
    adopts = after.history.enabled and (before is None or not before.history.enabled)
    if adopts:
        allowed.add(FILE)
    if (before is not None and old != new) or adopts:
        if old != new and overlapping(old, new):
            problems.append("the old and new review folders overlap: choose a separate review folder")
        if new and tree_paths(root, base, new):
            problems.append(f"the new review folder ({new}/) already contains tracked files: "
                            "choose an empty review folder")
        sources = {old + path[len(new):] for path in moved}
        allowed.update(sources)
        allowed.update(moved)
        if old != new and before is not None and before.history.enabled and after.history.enabled and old and new:
            left = tree_paths(root, base, old) - sources
            if left:
                problems.append(f"a review-folder move must carry every file at its same relative path: {min(left)}")
        if not isolate and old and not new:
            altered = [c.paths[0] for c in changes_between(root, base, "HEAD") if in_folder(c.paths[0], old)]
            if altered:
                problems.append(f"deactivating the review folder must leave its files unchanged: {min(altered)}")
    if settings and isolate:
        other = {c.paths[0] for c in changes_between(root, base, "HEAD")} - allowed
        if other:
            problems.append(f"the change alters {', '.join(settings)} and also changes {min(other)}. "
                            "Put the maintenance in its own change")
    return problems


def cited_report(names) -> str:
    """The report an A2 or A3 review cites: the last comma-separated item of AI-Reviewed-by, over all its names. Text
    before it is prose, also where it looks like a path: guessing there let a source file pass for a report."""
    items = [i.strip() for n in names for i in n.split(",") if i.strip()]
    return items[-1] if items else ""


def review_problems(root: Path, piece, findings: str | None, changed: set[str] | None = None) -> list[str]:
    """The check before the merge of a pull request that declares A1-A3 (PIECE, its AI review): the
    "AI-Review-Findings:" line FINDINGS, and for A2 and A3 the report that AI-Reviewed-by cites (cited_report): a
    link, or a file inside the repository that the change's commits add or modify (CHANGED, from
    committed_change_files; None: any file of the repository). What the report says is never read: its form is the
    repository's business."""
    from .model import findings_problems
    level = piece.level if piece else None
    problems = findings_problems(level, findings, required=True)
    if level in ("A2", "A3"):
        problem = _report_problem(root, level, cited_report(piece.names), changed)
        problems += [problem] if problem else []
    return problems


def _report_problem(root: Path, level: str, report: str, changed: set[str] | None) -> str | None:
    import os
    from .history import _git, git_name
    from .model import REPORT_LINK, names_report
    where = "a file of the repository" if changed is None else "a file in this change"
    none = (f"{level} needs its review report as the last item of {AI_REVIEWED}, after a comma: the path of {where}, "
            f"or a link, and nothing else (\"GPT Sol (OpenAI), reviews/pull12.md\"; found {report!r})")
    if not report or REPORT_LINK.fullmatch(report):
        return None if report else none
    top = Path((_git(root, "rev-parse", "--show-toplevel", check=False) or str(root)).strip()).resolve()
    full, spelling = (root / report).resolve(), Path(os.path.abspath(root / report))
    if not full.is_relative_to(top) or not spelling.is_relative_to(top):
        return (f"the review report {report} is outside the repository: commit this review's report with the pull "
                "request, or link it")
    rel = git_name(spelling.relative_to(top).as_posix())
    if changed is not None and rel in changed:
        # The named report itself must have committed bytes. Resolving a loose symlink
        # through the checkout could substitute a different report.
        entry = _entry_at(top, "HEAD", rel)
        if entry is not None and entry[0].startswith("100"):
            return None
        return f"the review report {report} isn't a regular file: commit the report itself, or link it"
    if full.is_file():
        if changed is None:
            return None
        if _git(top, "cat-file", "-e", f"HEAD:{rel}", check=False) is None:
            return (f"the review report {report} isn't committed: the check before the merge reads the change's "
                    "commits. Commit it with the pull request")
        return (f"the review report {report} isn't part of this change: it was there before, so it is an earlier "
                "review's. Commit this review's report with the pull request")
    if not names_report(report) or re.search(r"\s", report.rpartition("/")[0]):
        return none  # no path, or words before one ("see reviews/pull12.md")
    if changed is None:
        return f"the review report {report} doesn't exist: commit it, or link it"
    return f"the review report {report} isn't in this change: commit it with the pull request"


def self_review(records: list, own=None, landing=None):
    """The whole-change level and the raw finding for the PR summary.

    LANDING is called only if a self record could raise the level. A missing review or empty
    population gives A0. The finding is independent of that level and never part of its declaration.
    """
    from .config import SELF
    from .history import _level_value, pieces_from_values
    from .model import FINDINGS_REVIEWS, worst_findings
    found, by_file = [], {}
    for a in sorted(records, key=lambda a: (a.filename, a.index)):
        piece = pieces_from_values(a.values, f"{a.filename} attestation [{a.index}]", "declared").get(2) \
            if a.commit == SELF else None
        if piece is not None:
            found.append(piece)
            by_file.setdefault(a.path, []).append(piece)
    if not found:
        return own, None
    files = landing() if landing is not None else ((p, True) for p in by_file if p is not None)
    # Pathless historical records name every file. An override holds its file at A0.
    every = by_file.get(None, [])
    low = None
    for path, eligible in files:
        level = max((_level_value(p.level) for p in by_file.get(path, []) + every), default=0) if eligible else 0
        low = level if low is None else min(low, level)
        if low <= 0:
            break  # more blame cannot change the whole at A0
    low = low or 0
    best = own
    if low > 0 and (own is None or _level_value(own.level) <= low):
        same = [p for p in found if _level_value(p.level) == low]
        best = replace(same[-1], names=tuple(dict.fromkeys(name for p in same for name in p.names)), findings=None)
    given = [p.findings for p in found if p.level in FINDINGS_REVIEWS and p.findings is not None]
    return best, worst_findings(given) if given else None


def proposal_problem(root: Path, base: str, head: str, preview_topic: str | None = None) -> str | None:
    """Require the topic to contain the current target and verify a designated preview's shape."""
    from .history import _git
    again = "Take the target in (merge or rebase) and check again"
    topic = head
    if preview_topic is not None:
        parents = _git(root, "rev-list", "--parents", "-n", "1", head).split()[1:]
        refresh = f"Refresh the preview from the current target and topic. {again}"
        if len(parents) != 2:
            return f"the preview is ambiguous: expected exactly two parents. {refresh}"
        if parents != [base, preview_topic]:
            return f"the preview is stale: its parents don't match the current target and topic. {refresh}"
        topic = preview_topic
        if _git(root, "rev-parse", f"{head}^{{tree}}") != _git(root, "rev-parse", f"{topic}^{{tree}}"):
            return f"the preview tree differs from the topic tree. {refresh}"
    fork = _git(root, "merge-base", base, topic, check=False)
    if fork is None:
        _git(root, "rev-list", "--count", base, topic)  # distinguish unreadable history from an unrelated topic
    if fork != base + "\n":
        return f"the target moved: the topic does not contain its current tip. {again}"
    return None


def _entry_at(root: Path, rev: str, path: str) -> tuple[str, str] | None:
    """(mode, object) of the file PATH (relative to ROOT) at the commit REV; None where it has none."""
    from .history import _git
    out = _git(root, "ls-tree", "-z", "--full-name", rev, "--", f"./{path}")
    for row in out.split("\0"):
        meta, _, name = row.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and name:
            return parts[0], parts[2]
    return None


def _entries_of(root: Path, rev: str) -> dict[str, tuple[str, str]]:
    """Path (relative to ROOT) -> (mode, object) of everything below ROOT at the commit REV, folders included."""
    from .history import _git
    out = {}
    for row in _git(root, "ls-tree", "-r", "-t", "-z", rev).split("\0"):
        meta, _, name = row.partition("\t")
        if name:
            mode, _, blob = meta.split()
            out[name] = mode, blob
    return out


def self_record_problems(root: Path, base: str | None, records: list, config: Config) -> list[str]:
    """A new self entry names a file the change touches, with the exact blob it lands."""
    from .config import SELF
    if not base:
        return []
    out: list[str] = []
    records = [a for a in records if a.commit == SELF]
    # both trees read once: a large change has an entry for each of its files
    tip, start = (_entries_of(root, "HEAD"), _entries_of(root, base)) if records else ({}, {})
    for a in records:
        where = f"{a.filename} entry {a.index}"
        if a.path is None or a.blob is None:
            missing = ("neither 'path' nor 'blob'" if a.path is None and a.blob is None else
                       "no 'path'" if a.path is None else "no 'blob'")
            out.append(f"{where} has {missing}: the review of a change names each file it reviewed and its content "
                       "as reviewed. Delete the entry and record the review with 'aisignoff attest --self', which "
                       "writes one entry per file")
            continue
        annotation = config.match(a.path)
        if annotation is not None and annotation.precedence == "override":
            out.append(f'{where} reviews {a.path}, which precedence = "override" holds at A0. Remove this entry')
            continue
        now, before = tip.get(a.path), start.get(a.path)
        again = f"'aisignoff attest --self {a.path}'"
        if now is not None and now[0] in ("160000", "040000"):
            out.append(f"{where} names {a.path}, which is not a file: a review of a change names files only")
        elif now is None or now == before:
            what = "doesn't have it" if now is None else "doesn't change it"
            out.append(f"{where} reviewed {a.path}, and the change {what}: the entry reviews nothing of this change. "
                       "Delete it ('aisignoff attest --self' removes it when it records the review again)")
        elif now[1] != a.blob:
            out.append(f"{where} reviewed {a.path} as {a.blob[:12]}, and the change has it as {now[1][:12]} now: "
                       f"review it again ({again})")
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
    from .gate import judge
    from .model import validate
    if gate is not None and lands:
        # the hard rules only, as judge reads them (model names by the ranking where it has one)
        return validate(d, gate=True, words=not gate.models)
    return judge(d, gate, axes={0, 1})
