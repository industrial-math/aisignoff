"""Role guides for AI agents: what a developing agent declares, and how a reviewing agent reviews.

The text lives once, in guides/<role>.md. `aisignoff guide --role ROLE` prints it, followed by what
this repository's SIGNOFF.toml sets. `--skills` writes the same text as Claude skills, and
`--agents-md` (and `init`) point AGENTS.md at the command.
"""
from __future__ import annotations

import json
import re

from importlib.resources import files
from pathlib import Path

from . import __version__
from .config import FILENAME, ConfigError, load

ROLES = ("dev", "review")
SKILL_DESCRIPTIONS = {
    "dev": "How to declare AI use with aisignoff when you write or change code or text in this repository: "
           "generation level, Assisted-by, and what to leave to the reviewers. Use before committing or "
           "opening a pull request.",
    "review": "How to review a change as an independent AI reviewer under aisignoff: read-only, the A1-A3 "
              "levels, the severity scale and the AI-Review-Findings line. Use when asked to review a change.",
}
MARK_BEGIN = "<!-- aisignoff:begin -->"
MARK_END = "<!-- aisignoff:end -->"
AGENTS_SNIPPET = f"""{MARK_BEGIN}
## AI signoff

This repository declares AI use with [aisignoff](https://www.industrial-mathematics.org/aisignoff/).
Before you commit or open a pull request, run `aisignoff guide --role dev` and follow it.
If you are reviewing a change instead, run `aisignoff guide --role review`: a reviewer only reviews and changes nothing.
{MARK_END}
"""


def text(role: str) -> str:
    """The guide for ROLE, for the installed version of aisignoff."""
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r} (use {' or '.join(ROLES)})")
    raw = files("aisignoff").joinpath("guides", f"{role}.md").read_text(encoding="utf-8")
    return raw.replace("{{version}}", __version__)


def repository_notes(root: Path) -> list[str]:
    """What this repository's SIGNOFF.toml sets that the guide's reader needs, as Markdown lines."""
    try:
        config = load(root)
    except ConfigError as e:
        return ["## This repository", "", f"`SIGNOFF.toml` doesn't load: {e}"]
    if config.path is None:
        return ["## This repository", "", "No `SIGNOFF.toml` here: run this command in the repository's root, "
                "or pass `--root`."]
    h = config.history
    out = ["## This repository", ""]
    if h.enabled and h.merge_method == "rebase":
        out.append("- `[history]` is on and pull requests are rebased: **every commit message declares its own "
                   "lines**; the pull request description lands nowhere.")
    elif h.enabled:
        out.append(f"- `[history]` is on and pull requests land as a {h.merge_method}: **the pull request "
                   "description declares the change**. A commit pushed to the default branch directly declares "
                   "itself.")
        if h.undeclared == "error" or h.require_trailers_since:
            out.append("- Every commit that lands lines on the default branch must declare them "
                       "(`undeclared = \"error\"` or `require-trailers-since`).")
    else:
        out.append("- No `[history]`: declarations are per file, in the `[[annotations]]` of `SIGNOFF.toml`.")
    if config.policy.rules:
        rules = []
        for gen in ("*", "G0", "G1", "G2", "G3"):
            req = config.policy.rules.get(gen)
            if req:
                parts = ", ".join(req[k] for k in ("human", "ai") if k in req)
                rules.append(f"{'every level' if gen == '*' else gen}: at least {parts}")
        out.append(f"- Minimum review levels (`[policy]`, deprecated): {'; '.join(rules)}. The check before the "
                   "merge fails below them.")
    if config.review_dir:
        out.append(f"- The review folder is `{config.review_dir}/`: it holds the AI reviews, needs no declaration, and "
                   f"a change may only add files to it. `{FILENAME}` is the file a person signs off.")
    else:
        out.append("- No review folder (`[review] dir = \"\"`).")
    if config.exclude:
        out.append(f"- Need no declaration (`exclude`): {', '.join(f'`{p}`' for p in config.exclude)}.")
    out += gate_notes(root)
    return out


def gate_notes(root: Path) -> list[str]:
    """The gate's rules (gate.py), for the agent that writes or reviews: which models it may name, and how."""
    from .gate import GateError, load, summary
    try:
        rules = load(root, None)
    except (GateError, OSError) as e:
        return ["", "## The gate", "", f"The gate's rules can't be read here ({e}). Ask the person what to declare."]
    if rules is None:
        return ["", "## The gate", "", "No gate rules (`.github/aisignoff-gate.toml`, or the organisation's default): "
                "name models as precisely as you can, with their version and vendor."]
    return ["", "## The gate", "",
            "The check before the merge reads these rules. Name every model in `Assisted-by` and `AI-Reviewed-by` "
            "as the ranking does, with its version, the vendor in brackets and your effort in square brackets, "
            "for example `Claude Opus 6 (Anthropic) [effort=high]`. Without an effort, the model's default effort "
            "counts, or else its smallest tier. A model or effort the ranking doesn't have fails the check, and so "
            "does one below a path's tier. If you can't meet a rule, tell the person instead of declaring something "
            "else.", "",
            "**Your effort** is a setting of the tool that runs you, which you can read but not see in your context: "
            "Claude Code sets the environment variable `CLAUDE_EFFORT` for the commands you run; Codex has it as "
            "`model_reasoning_effort` in its `config.toml` (in `$CODEX_HOME`, by default `~/.codex/`), or in the "
            "`-c model_reasoning_effort=...` it was started with; `AISIGNOFF_EFFORT` is set by a workflow or a person "
            "for any tool. Look it up instead of guessing; if you can't find it, leave the effort out. "
            "`aisignoff pr-body --model \"<your model as the ranking names it>\"` ticks your box and fills in the "
            "effort from `AISIGNOFF_EFFORT` or `CLAUDE_EFFORT` (or `--effort`).", "",
            summary(rules).rstrip("\n")]


def full(role: str, root: Path) -> str:
    return text(role).rstrip("\n") + "\n\n" + "\n".join(repository_notes(root)) + "\n"


def skill(role: str) -> str:
    """A Claude skill (SKILL.md) that hands over to the command and carries the guide as a fallback."""
    return (f"---\nname: aisignoff-{role}\ndescription: {json.dumps(SKILL_DESCRIPTIONS[role])}\n---\n\n"
            f"Run `aisignoff guide --role {role}` in the repository's root and follow what it prints: it matches "
            "the aisignoff version this repository uses and adds what its `SIGNOFF.toml` sets.\n\n"
            f"If aisignoff isn't installed, follow the guide below, written by aisignoff {__version__} "
            f"(`aisignoff guide --skills` rewrites it).\n\n" + text(role))


def write_skills(directory: Path) -> list[Path]:
    written = []
    for role in ROLES:
        path = directory / f"aisignoff-{role}" / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(skill(role), encoding="utf-8")
        written.append(path)
    return written


class GuideError(Exception):
    """An agent instructions file that can't be read or written as UTF-8 text."""


def read_pointer_file(path: Path) -> str | None:
    """The text of an agent instructions file, None if it doesn't exist."""
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8", newline="") as fh:  # line ends as they are: a CRLF file keeps them
            return fh.read()
    except UnicodeDecodeError as e:
        raise GuideError(f"{path} is not UTF-8 text, so the aisignoff section can't be added to it: {e}") from e
    except OSError as e:
        raise GuideError(f"{path} can't be read: {e.strerror or e}") from e


def check_pointer_files(root: Path) -> None:
    """Fail before anything is written when AGENTS.md or CLAUDE.md can't take the section."""
    for name in ("AGENTS.md", "CLAUDE.md"):
        read_pointer_file(root / name)


def _section(text: str) -> tuple[int, int] | None:
    """Where the aisignoff section is in TEXT: (the start of its begin marker, the end of its end marker), or None.
    The markers count on lines of their own, as aisignoff writes them, and outside fenced code blocks: a marker
    mentioned in the text or shown in an example isn't one. Of several begin markers, the one closest before the
    end marker counts, so that nothing of the project's own text can end up between them."""
    begins: list[int] = []
    fence = None  # the fence that opened the code block we're in: its character and length
    at = 0
    for line in text.splitlines(keepends=True):
        bare = line.strip()
        opener = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence is not None:
            if opener and opener.group(1)[0] == fence[0] and len(opener.group(1)) >= fence[1] \
                    and not line.strip()[len(opener.group(1)):].strip():
                fence = None
        elif opener:
            fence = (opener.group(1)[0], len(opener.group(1)))
        elif bare == MARK_BEGIN:
            begins.append(at)
        elif bare == MARK_END and begins:
            return begins[-1], at + len(line.rstrip("\r\n"))
        at += len(line)
    return None


def add_pointer(path: Path, create: bool) -> str | None:
    """Add the aisignoff section to an agent instructions file such as AGENTS.md, or bring it up to date.

    Returns what happened ("created", "added", "updated"), or None when nothing changed."""
    if not path.exists():
        if not create:
            return None
        path.write_text("# Instructions for AI agents\n\n" + AGENTS_SNIPPET, encoding="utf-8")
        return "created"
    old = read_pointer_file(path)
    eol = "\r\n" if "\r\n" in old else "\n"
    snippet = AGENTS_SNIPPET.replace("\n", eol)
    span = _section(old)
    if span:
        new = old[:span[0]] + snippet.rstrip("\r\n") + old[span[1]:]
        if new == old:
            return None
        path.write_text(new, encoding="utf-8", newline="")
        return "updated"
    sep = "" if not old or old.endswith(eol * 2) else (eol if old.endswith("\n") else eol * 2)
    path.write_text(old + sep + snippet, encoding="utf-8", newline="")
    return "added"


def point_agents(root: Path) -> list[str]:
    """Point AGENTS.md (created if missing) and an existing CLAUDE.md at the guides; one message per change."""
    messages = []
    for name, create in (("AGENTS.md", True), ("CLAUDE.md", False)):
        done = add_pointer(root / name, create)
        if done:
            messages.append({"created": f"Created {root / name} with the aisignoff section",
                             "added": f"Added the aisignoff section to {root / name}",
                             "updated": f"Updated the aisignoff section in {root / name}"}[done])
    return messages
