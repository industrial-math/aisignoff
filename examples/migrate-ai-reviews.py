#!/usr/bin/env python3
"""Record once the AI reviews that landed commit messages declared before aisignoff 0.37.

Since 0.37, a commit message or pull request description declares generation and human review only, and an AI
review (A1-A3, its reviewer and its findings) is recorded in a record file of the review folder. The AI reviews that
landed messages gave (`AI-Review:` key lines, or the ticked A boxes of the pull request template, with
`AI-Reviewed-by` and `AI-Review-Findings`) are no longer read: those lines are A0 now.

This script walks the default branch's first-parent history, reads each commit's AI review the way aisignoff 0.36
read it, and writes one record file, `<review folder>/<date>-migrated-ai-reviews.toml`, with an entry
`commit = "<full hash>"` for each commit that declared A1, A2 or A3, oldest first. It prints what it wrote and what
it skipped (declarations that 0.36 read as invalid), and changes nothing else. Commits at or before
`[history] ai-reviews-since` are skipped: their reviews were reset.

The migrated reviews are recorded now, so they count after every review recorded before. Where a record file of the
folder, added after a commit, already reviews that commit's lines again (an entry that names the commit, or the
content of a file it changed), the commit's entry is written without `AI-Review-Findings`: such an entry keeps its
level and reviewer and leaves the findings of its lines as they were, so that a finding the later review cleared
stays cleared. The script says so for each commit. It refuses to write when a record file that this script
wrote already names one of the commits (it ran before), and names them; `--force` writes them again, without
findings.

Run it on an up-to-date clone of the default branch, read the file, and open a review pull request with it (see
"To 0.37" in the upgrading guide). Standard library only; Python 3.11 or later and git.

    python3 migrate-ai-reviews.py [--root DIR] [--branch NAME] [--to FILE] [--dry-run] [--force]
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

# ---------------------------------------------------------------- the message grammar of aisignoff 0.36
# A copy of the parts of aisignoff 0.36.0 (history.py, model.py) that read an AI review from a message. This is the
# last place that needs them: aisignoff itself no longer reads AI reviews from messages.

AIR, AI_REVIEWED, FINDINGS = "AI-Review", "AI-Reviewed-by", "AI-Review-Findings"
KEYS = ("AI-Generation", "Human-Review", AIR, "Assisted-by", AI_REVIEWED, "Reviewed-by")
REVIEWS = ("A1", "A2", "A3")
SEVERITIES = ("none", "trivial", "minor", "major", "critical")

_FENCE = re.compile(r"^ {0,3}(```+|~~~+)")
_KEY_LINE = re.compile(r"^([A-Za-z][A-Za-z-]*):[ \t]*(.*?)\s*$")
_CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
_BOX = re.compile(r"^ {0,3}[-*]\s+\[([ xX])\]\s+(.*)$")
_BOX_LEVEL = re.compile(r"^\*\*([GHA][0-3])\*\*")
_BOX_MODEL = re.compile(r"^\*\*([^*:]+)\*\*\s*(\([^()]*\))?\s*(\[[^\[\]]*\])?$")
_BOX_OTHER = re.compile(r"^\*\*Other:\*\*\s*(.*)$")
_NOT_WRAPPED = re.compile(r"^(?:[A-Za-z][\w-]*:|\s*(?:[-*+]\s+)?[*_]*" + FINDINGS + r"[*_]*\s*:)", re.I)
_BLOCK_START = re.compile(r"^ {0,3}(?:#{1,6}(?:[ \t]|$)|[-*+][ \t]|[0-9]+[.)][ \t]|>|([-*_])(?:[ \t]*\1){2,}[ \t]*$)")
_FINDINGS_LINE = re.compile(rf"^\s*(?:[-*+]\s+)?[*_]*{FINDINGS}[*_]*\s*:[*_]*[ \t]*(.*?)\s*$", re.I)


def canonical_key(name: str) -> str | None:
    return next((k for k in KEYS if k.lower() == name.strip().lower()), None)


def _git_lines(text: str) -> list[str]:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [line[:-1] if line.endswith("\r") else line for line in lines]


def _indented(line: str) -> bool:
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


def prose_lines(text: str) -> list[str]:
    """The lines of a message that count: outside code blocks, without HTML comments (CommonMark 0.31)."""
    out, fence, comment = [], None, False
    for line in _git_lines(text):
        if comment:
            j = line.find("-->")
            if j < 0:
                continue
            comment, line = False, " " + line[j + 3:]
        elif fence:
            m = _FENCE.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line[m.end():].strip(" \t"):
                fence = None
            out.append("")
            continue
        elif _indented(line):
            out.append("")
            continue
        else:
            m = _FENCE.match(line)
            if m and not (m.group(1)[0] == "`" and "`" in line[m.end():]):
                fence = m.group(1)
                out.append("")
                continue
        line, comment = _without_comments(line)
        out.append(line)
    return out


def boxes(text: str) -> list[tuple[bool, str, str]]:
    items: list[list] = []
    joinable = False
    for line in prose_lines(text):
        m = _BOX.match(line)
        if m:
            items.append([m.group(1) != " ", m.group(2).strip(), m.group(2).strip()])
            joinable = True
        elif joinable and line.strip() and not _BLOCK_START.match(line) and not _NOT_WRAPPED.match(line):
            items[-1][1] += " " + line.strip()
        else:
            joinable = False
    return [(t, x, own) for t, x, own in items]


def findings_value(value: str) -> str:
    before = None
    while before != value:
        before, value = value, value.strip().strip("*_`").strip().rstrip(".!")
    return value.lower()


def findings_line(text: str) -> str | None:
    """The findings value that counts ("" if left empty, None without a line): an invalid one first, then the most
    severe; an empty one only when no other is filled in."""
    values = [m.group(1).strip().strip("*_`").strip() for line in prose_lines(text)
              if (m := _FINDINGS_LINE.match(line))]
    if not values:
        return None
    filled = [v for v in values if v.strip()]
    if not filled:
        return values[-1]
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    worst = max(filled, key=lambda v: rank.get(findings_value(v), len(rank)))
    return findings_value(worst) if findings_value(worst) in rank else worst


def from_key_lines(text: str) -> tuple[str | None, list[str], list[str]]:
    """The AI review of the key lines: (level, names, problems); conflicting levels are a problem."""
    level, names, problems = None, [], []
    for line in prose_lines(text):
        m = _KEY_LINE.match(line)
        if not m:
            continue
        key, v = canonical_key(m.group(1)), m.group(2)
        if not v:
            continue
        if key == AIR:
            if level is not None and level != v:
                problems.append(f"conflicting {AIR} lines ({level}, {v})")
            level = v
        elif key == AI_REVIEWED and v not in names:
            names.append(v)
    return level, names, problems


def from_boxes(text: str) -> tuple[str | None, list[str], bool]:
    """The AI review of the ticked boxes: (level, names, whether a G, H or A box is ticked). A boxes that are there
    with none ticked are A0."""
    ticked_levels, seen, models, reviewer, any_ticked = [], set(), [], {}, False
    for ticked, item, own in boxes(text):
        level = _BOX_LEVEL.match(item)
        if level:
            code = level.group(1)
            seen.add(code[0])
            any_ticked = any_ticked or ticked
            if code[0] == "G":
                models = []
            if ticked and code[0] == "A":
                ticked_levels.append(code)
            found = re.search(r"\bModel\b[^:]*:(.*)", item) if ticked and code[0] == "A" else None
            if found and found.group(1).strip():
                reviewer[code] = found.group(1).strip()
            continue
        if not ticked or "G" not in seen or "H" in seen:
            continue
        other = _BOX_OTHER.match(item)
        if other:
            if other.group(1).strip():
                models.append(other.group(1).strip())
            continue
        model = _BOX_MODEL.match(own) or _BOX_MODEL.match(item)
        if model:
            models.append(" ".join(x for x in (model.group(1).strip(), model.group(2), model.group(3)) if x))
    if "A" not in seen:
        return None, [], any_ticked
    top = max(ticked_levels) if ticked_levels else "A0"
    if top in reviewer:
        names = [reviewer[top]]
    elif top == "A1":
        names = [f"{m}, new session without the generating conversation" for m in models]
    else:
        names = []
    return top, names, any_ticked


def ai_review(body: str) -> tuple[str | None, list[str], str | None, list[str]]:
    """A message's AI review as aisignoff 0.36 read it: (level, AI-Reviewed-by, findings, problems)."""
    line_level, line_names, problems = from_key_lines(body)
    box_level, box_names, box_ticked = from_boxes(body)
    if line_level is not None and not box_ticked:
        box_level = None  # a template left unticked next to key lines: the lines declare
    level, names = (line_level, line_names) if line_level is not None else (box_level, box_names)
    if line_level is not None and box_level is not None \
            and (line_level, frozenset(line_names)) != (box_level, frozenset(box_names)):
        problems.append(f"{AIR} differs as key lines ({line_level}) and as ticked boxes ({box_level})")
    if level not in REVIEWS:
        return level, names, None, problems
    if not [n for n in names if any(c.isalnum() for c in n)]:
        problems.append(f"{level} without {AI_REVIEWED}")
    value = findings_line(body)
    findings = findings_value(value) if value and findings_value(value) in SEVERITIES else None
    if value and findings is None:
        problems.append(f"invalid {FINDINGS} {value!r}")
    return level, names, findings, problems


# ---------------------------------------------------------------- the repository
def git(root: Path, *args: str, check: bool = True) -> str:
    env = {**os.environ, "LC_ALL": "C", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_NO_REPLACE_OBJECTS": "1"}
    r = subprocess.run(["git", "-C", str(root), "-c", "log.showSignature=false", "-c", "i18n.logOutputEncoding=UTF-8",
                        *args], capture_output=True, env=env)
    if r.returncode and check:
        sys.exit(f"git {args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "surrogateescape") if r.returncode == 0 else ""


def default_branch(root: Path, setting: str | None) -> str:
    if setting:
        names = [setting]
    else:
        remote = git(root, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD", check=False).strip()
        names = [remote.split("/", 1)[1]] if "/" in remote else ["main", "master"]
    for name in names:
        for ref in (f"refs/remotes/origin/{name}", f"refs/heads/{name}"):
            if git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False).strip():
                return ref
    sys.exit(f"no default branch found (tried {', '.join(names)}): name it with --branch")


MARK = "examples/migrate-ai-reviews.py"   # in the comment at the top of the file this script writes


def later_records(root: Path, tip: str, folder: str, order: dict[str, int]) -> list[tuple[str, int, list[dict], bool]]:
    """(name, the ordinal of the first-parent commit that added it, its entries, whether this script wrote it) of
    each record file of the review folder on the default branch."""
    names = git(root, "ls-tree", "-z", "--name-only", f"{tip}", "--", f"{folder}/", check=False).split("\0")
    out = []
    for name in names:
        if not name.endswith(".toml") or "/" in name[len(folder) + 1:]:
            continue
        added = git(root, "log", "--first-parent", "--diff-filter=A", "--no-renames", "-1", "--format=%H", tip, "--",
                    name, check=False).strip()
        text = git(root, "show", f"{tip}:./{name}")
        try:
            entries = tomllib.loads(text).get("attestations", [])
        except tomllib.TOMLDecodeError:
            continue  # aisignoff refuses it: lint says so
        out.append((name, order.get(added, 0), [e for e in entries if isinstance(e, dict)], MARK in text))
    return out


def changed_files(root: Path, sha: str) -> set[str]:
    """The files a commit of the default branch changed, against its first parent."""
    out = git(root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-z", "--relative", "-m",
              "--first-parent", sha, check=False)
    return {name for name in out.split("\0") if name}


def toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)  # JSON's escapes are TOML's for a basic string


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], allow_abbrev=False)
    parser.add_argument("--root", default=".", help="the project root, with SIGNOFF.toml (default: .)")
    parser.add_argument("--branch", help="the default branch (default: [history] default-branch, origin's, or "
                        "main or master)")
    parser.add_argument("--to", metavar="FILE", help="the record file to write (default: "
                        "<review folder>/<date>-migrated-ai-reviews.toml)")
    parser.add_argument("--dry-run", action="store_true", help="only print what would be written and skipped")
    parser.add_argument("--force", action="store_true", help="write also when a record file this script wrote "
                        "already names one of the commits (those entries are written without findings)")
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        config = tomllib.loads((root / "SIGNOFF.toml").read_text(encoding="utf-8").removeprefix("\ufeff"))
    except FileNotFoundError:
        config = {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        sys.exit(f"SIGNOFF.toml can't be read: {e}")
    history = config.get("history", {}) if isinstance(config.get("history"), dict) else {}
    folder = (config.get("review") or {}).get("dir", "reviews") if isinstance(config.get("review", {}), dict) \
        else "reviews"
    folder = "/".join(p for p in str(folder).split("/") if p not in ("", "."))
    if not folder:
        sys.exit('[review] dir is "": there is no review folder to record the reviews in')
    tip = default_branch(root, args.branch or history.get("default-branch"))
    since = history.get("ai-reviews-since")
    reset: set[str] = set()
    if since:
        reset = set(git(root, "rev-list", "--first-parent", since, "--").split())
        if not reset:
            sys.exit(f"[history] ai-reviews-since: {since} is not a commit here")
    log = git(root, "log", "--first-parent", "--format=%H%x00%P%x00%s%x00%an <%ae>%x00%B%x00", tip)
    fields = log.split("\0")
    commits = []
    for i in range(0, len(fields) - 4, 5):
        commits.append((fields[i].strip(), fields[i + 2].strip(), fields[i + 4]))
    entries, skipped, before_reset = [], [], 0
    for sha, subject, message in reversed(commits):  # oldest first: the order of the history
        body = message.split("\n", 1)[1] if "\n" in message else ""
        level, names, findings, problems = ai_review(body)
        if level not in REVIEWS:
            if level not in (None, "A0"):
                skipped.append((sha, subject, f"invalid {AIR} {level!r}"))
            continue
        if sha in reset:
            before_reset += 1
            continue
        if problems:
            skipped.append((sha, subject, "; ".join(problems)))
            continue
        entries.append((sha, subject, level, names, findings))
    target = Path(args.to) if args.to else \
        root / folder / f"{datetime.date.today().isoformat()}-migrated-ai-reviews.toml"
    # the records of the folder that review a commit's lines again after it: the migrated entry, recorded now, would
    # come after them and reopen a finding they cleared, so it leaves the findings as they are
    order = {sha: n for n, (sha, _s, _m) in enumerate(reversed(commits), 1)}
    records = later_records(root, tip, folder, order)
    already: dict[str, list[str]] = {}
    later: dict[str, str] = {}
    for sha, _subject, _level, _names, _findings in entries:
        files = None
        for name, at, record, migrated in records:
            for n, e in enumerate(record, 1):
                if str(e.get("commit", "")).lower() == sha:
                    # an entry of a file this script wrote: it ran before. Any other entry for the commit is a later
                    # review of it, which keeps its findings
                    if migrated:
                        already.setdefault(sha, []).append(f"{name} entry {n}")
                    later.setdefault(sha, name)
                elif at > order[sha] and e.get("blob") and "commit" not in e:
                    files = changed_files(root, sha) if files is None else files
                    if e.get("path") in files:
                        later.setdefault(sha, name)
    if already and not args.force:
        for sha, where in already.items():
            print(f"{sha[:12]} has an entry already: {', '.join(where)}")
        refused = (f"{len(already)} commit(s) are in a record file this script wrote already (it ran before), so "
                   "nothing is written. Pass --force to record them again, without findings")
        if not args.dry_run:
            sys.exit(refused)
        print(refused)
    entries = [(sha, subject, level, names, None if sha in later else findings)
               for sha, subject, level, names, findings in entries]
    for sha, subject, level, names, findings in entries:
        print(f"{'would record' if args.dry_run else 'recorded'} {sha[:12]} {level}"
              + (f" without findings: {later[sha]}, recorded after it, reviews its lines again and keeps its findings"
                 if sha in later else f" ({findings})" if findings else " (no findings given)") + f": {subject[:60]}")
    for sha, subject, why in skipped:
        print(f"skipped {sha[:12]}: {why}: {subject[:60]}")
    if before_reset:
        print(f"skipped {before_reset} commit(s) at or before [history] ai-reviews-since: their reviews were reset")
    print(f"{len(entries)} AI review(s) to record, {len(skipped)} invalid declaration(s) skipped")
    if args.dry_run or not entries:
        return 0
    if target.exists():
        sys.exit(f"{target} exists: a record file is never overwritten, name another one with --to")
    lines = ["# The AI reviews that landed commit messages declared before aisignoff 0.37, recorded once by",
             "# examples/migrate-ai-reviews.py, in the order of the history.", "version = 1"]
    for sha, _subject, level, names, findings in entries:
        lines += ["", "[[attestations]]", f"commit = {toml_string(sha)}", f"{AIR} = {toml_string(level)}"]
        shown = names[0] if len(names) == 1 else "[" + ", ".join(toml_string(n) for n in names) + "]"
        lines.append(f"{AI_REVIEWED} = {toml_string(shown) if len(names) == 1 else shown}")
        if findings:
            lines.append(f"{FINDINGS} = {toml_string(findings)}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "x", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
