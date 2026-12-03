"""The declarations of the changes that landed: one per commit of the default branch's first-parent history
(a merged pull request's merge or squash commit), read from its message as the check before the merge reads
a pull request description. `aisignoff badge --commits` counts them, for repositories that declare changes
but not files (no SIGNOFF.toml needed).

Where the repository has a SIGNOFF.toml, its [[commits]] corrections count. Commits are counted by the hard rules only, as
lint reads history: an AI review that names no reviewer, an axis with conflicting levels in one message, or a
level that isn't one ("g3"), is unknown. Whether a reviewer is a self-check or the model that wrote the change
is judged before the merge, never here."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .config import load
from .history import HistoryError, _git, combine, _prose_lines, _records, check_git, parse_landed, pieces_from_values, short
from .model import AI, GENERATION, HUMAN, LEVEL_KEYS, TODO, error_axes, validate

FORMAT = "%H%x00%P%x00%s%x00%an <%ae>%x00%B%x00"
UNKNOWN = "unknown"

# The first version of the policy declared "AI-Verification: V0-V3" instead of human and AI review. Commit
# messages can't be rewritten, so those commits keep counting, mapped conservatively: what V0-V3 can't tell
# is unknown.
_VERIFICATION = re.compile(r"^AI-Verification:[ \t]*(V[0-3])[ \t]*$", re.I)
_V_HUMAN = {"V0": "H2", "V3": "H2"}
_V_AI = {"V1": "A2", "V2": "A2", "V3": "A2"}


@dataclass
class Changes:
    """How many of the commits declare which level, per axis."""

    commits: int = 0
    generation: Counter = field(default_factory=Counter)
    human: Counter = field(default_factory=Counter)
    ai: Counter = field(default_factory=Counter)
    boxes: int = 0  # declared with the ticked boxes of the pull request template
    legacy: int = 0  # declared with the V0-V3 trailers of the first policy
    corrected: int = 0  # with a [[commits]] entry of SIGNOFF.toml
    lowered: int = 0  # an AI review of A1-A3 that names no reviewer: unknown
    conflicting: int = 0  # an axis with conflicting levels, counted as unknown
    incomplete: int = 0  # an axis that breaks a hard rule (H1 without Reviewed-by, ...), counted as unknown
    problems: list[str] = field(default_factory=list)

    @property
    def declared(self) -> int:
        return sum(self.generation.values())

    @property
    def trailers(self) -> int:
        return self.declared - self.boxes - self.legacy


def _verification(body: str) -> str | None:
    for line in _prose_lines(body):
        m = _VERIFICATION.match(line)
        if m:
            return m.group(1).upper()
    return None


def _level(piece, levels: dict) -> str:
    """A piece's level as counted: unknown where it is missing, left TODO or not a level."""
    if piece is None or piece.level in (None, TODO):
        return UNKNOWN
    level = str(piece.level)  # as lint reads it: "g3" is no level
    return level if level in levels else UNKNOWN


def _corrections(root: Path, config) -> dict[str, dict]:
    """Commit -> the axes its [[commits]] entries of SIGNOFF.toml correct (entries that name no commit of
    this repository are lint's to report)."""
    out: dict[str, dict] = {}
    for entry in config.commits:
        sha = (_git(root, "rev-parse", "--verify", "--quiet", f"{entry.commit}^{{commit}}", check=False) or "").strip()
        if sha:
            out.setdefault(sha, {}).update(
                pieces_from_values(entry.values, f"{entry.filename} [[commits]] {short(sha)}", "commit"))
    return out


def _ai_as_defined(level: str, piece) -> str:
    """An AI review as the hard rules count it: A1-A3 that name no reviewer at all is unknown. Whether a
    reviewer is a self-check or the model that wrote the change is judged at the gate, before the merge,
    never in history."""
    reviewers = [n for n in (piece.names if piece is not None else ()) if n != TODO]
    if level in ("A1", "A2", "A3") and not reviewers:
        return UNKNOWN
    return level


def _check_settings(root: Path, config) -> None:
    """The [history] settings that name something must name something that exists, as for every other command
    (exit code 2): a count of the commits isn't made on a configuration that is wrong."""
    h = config.history
    if not h.enabled:
        return
    if h.default_branch and not any(
            _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
            for ref in (f"refs/remotes/origin/{h.default_branch}", f"refs/heads/{h.default_branch}")):
        raise HistoryError(f"[history] default-branch: there is no branch {h.default_branch} here (neither "
                           f"origin/{h.default_branch} nor {h.default_branch})")
    if h.ignore_revs_file and not (root / h.ignore_revs_file).is_file():
        raise HistoryError(f"[history] ignore-revs-file: {h.ignore_revs_file} does not exist")
    if h.require_trailers_since:
        since = (_git(root, "rev-parse", "--verify", "--quiet", f"{h.require_trailers_since}^{{commit}}", check=False)
                 or "").strip()
        # as lint reads it: a commit of the default branch (the one it names, else origin's, main or master)
        names = [h.default_branch] if h.default_branch else ["HEAD", "main", "master"]
        tips = [t.strip() for name in names for ref in (f"refs/remotes/origin/{name}", f"refs/heads/{name}")
                if (t := _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False))]
        tip = tips[0] if tips else (_git(root, "rev-parse", "--verify", "--quiet", "HEAD", check=False) or "").strip()
        on_branch = since and tip and (_git(root, "rev-list", "--first-parent", tip, check=False) or "").split().count(since)
        if not on_branch:
            raise HistoryError(f"[history] require-trailers-since: {h.require_trailers_since} is not a commit of the "
                               "default branch")


def count(root: Path, rev: str = "HEAD") -> Changes:
    """The declarations of the commits on the first-parent history of `rev`. Commits without a generation
    level (from before the policy) are not counted."""
    check_git()
    if (_git(root, "rev-parse", "--is-shallow-repository", check=False) or "").strip() == "true":
        # the counts would be of the commits at hand, not of the history
        raise HistoryError("this is a shallow clone (check out with fetch-depth: 0): the commits of the default "
                           "branch can't all be counted")
    config = load(root)  # no SIGNOFF.toml: today's scale, no corrections
    _check_settings(root, config)
    out = Changes()
    corrections = _corrections(root, config)
    log = _git(root, "log", "--first-parent", f"--format={FORMAT}", rev)
    for sha, _parents, _subject, author, message in _records(log or ""):
        out.commits += 1
        body = message.split("\n", 1)[1] if "\n" in message else ""
        pieces, both = parse_landed(body, author, f"commit {short(sha)}")
        if sha in corrections:
            pieces = {**pieces, **corrections[sha]}
        g = _level(pieces.get(0), GENERATION)
        if pieces.get(0) is None:
            continue  # no generation level at all: a commit from before the policy
        # a generation that is declared but isn't a level ("g3", TODO) is unknown; the other axes still count
        if sha in corrections:
            out.corrected += 1
        if both:
            out.problems.append(both)
        human, ai = pieces.get(1), pieces.get(2)
        if ai is not None and str(ai.level).upper() == "A-":  # "none" on the second policy's scale
            h, a = _level(human, HUMAN), "A0"
        else:
            h, a = _level(human, HUMAN), _level(ai, AI)
            defined = _ai_as_defined(a, ai)
            if defined != a:
                out.lowered += 1
                a = defined
        # conflicting levels for one axis in one message: that axis is unknown
        conflicts = {x for p in pieces.values() if p is not None for x in p.problems}
        bad = {k for x in conflicts for k in error_axes(x)}
        if bad:
            out.conflicting += 1
            out.problems += sorted(conflicts)
            g, h, a = (UNKNOWN if key in bad else v for key, v in zip(LEVEL_KEYS, (g, h, a)))
        # the hard rules, as lint reads history: an axis whose names are missing or wrong is unknown (H3 without the
        # responsible human, G2 without Assisted-by, a name left TODO); a missing axis or a TODO level is unknown
        # already (commits of the policies before, "AI-Review: A-" and the V0-V3 trailers, are counted as they
        # were meant)
        legacy = ai is not None and str(ai.level).upper() == "A-"
        hard = [] if legacy else [e for e in validate(combine([pieces.get(i) for i in range(3)]))
                                  if not e.startswith("missing ")]
        broken = {k for e in hard for k in error_axes(e)} - bad
        if broken:
            out.incomplete += 1
            g, h, a = (UNKNOWN if key in broken else v for key, v in zip(LEVEL_KEYS, (g, h, a)))
        if "pull request checkboxes" in pieces[0].source:
            out.boxes += 1
        elif human is None and ai is None and (v := _verification(body)):
            out.legacy += 1
            h = _V_HUMAN.get(v, UNKNOWN)
            a = _V_AI.get(v) or ("A0" if v == "V0" and g == "G0" else UNKNOWN)
        out.generation[g] += 1
        out.human[h] += 1
        out.ai[a] += 1
    return out


def summary_markdown(changes: Changes) -> str:
    """The job summary: how many commits are declared, and how."""
    lines = [f"### AI declarations\n\n{changes.declared} of {changes.commits} commits on the default branch are declared"]
    notes = [f"{changes.boxes} from the ticked questions of merged pull requests"] if changes.boxes else []
    if changes.legacy:
        notes.append(f"{changes.legacy} with the old V0-V3 trailers, mapped conservatively")
    if changes.trailers:
        notes.append(f"{changes.trailers} with \"Key: value\" lines")
    lines[0] += f" ({'; '.join(notes)}).\n" if notes else ".\n"
    how = []
    if changes.corrected:
        how.append(f"{changes.corrected} corrected by [[commits]] entries of SIGNOFF.toml.")
    if changes.lowered:
        how.append(f"{changes.lowered} with an AI review that names no reviewer, counted as unknown.")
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
