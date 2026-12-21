"""Role guides for AI agents: what a developing agent declares, and how a reviewing agent reviews.

The text lives in guides/. `aisignoff guide --role ROLE` prints a repository briefing followed by the role text.
`--skills` writes snapshots as Claude skills, and `--agents-md` (and `init`) point AGENTS.md at the command.
"""
from __future__ import annotations

import json
import re
import shlex

from importlib.resources import files
from pathlib import Path
from urllib.parse import quote

from . import __version__, gate, history, prbody
from .config import FILENAME, Config, ConfigError, committed_config, parse, read_toml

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
Before starting, use the aisignoff version pinned by this repository's CI and follow `aisignoff guide --role dev` for writing or `aisignoff guide --role review` for independent review. A reviewer changes no reviewed content.
{MARK_END}
"""


def text(role: str, review_dir: str | None = None) -> str:
    """The guide for ROLE, with a generic example path if no review folder is available."""
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r} (use {' or '.join(ROLES)})")
    guides = files("aisignoff").joinpath("guides")
    raw = guides.joinpath(f"{role}.md").read_text(encoding="utf-8")
    protected = guides.joinpath("protected-settings.md").read_text(encoding="utf-8").rstrip()
    return (raw.replace("{{version}}", __version__)
               .replace("{{protected_settings}}", protected)
               .replace("{{review_dir}}", shlex.quote(review_dir or "REVIEW_DIR")))


CI_VARIABLE = "AISIGNOFF_VERSION"


def ci_pin(remote: tuple[str, str, str] | None) -> tuple[str | None, str]:
    """The Actions version and its source, or why the pin is unknown."""
    if remote is None:
        return None, "no GitHub repository could be identified from the Git remote"
    host, owner, repo = remote
    suffix = f"actions/variables/{CI_VARIABLE}"
    for scope, name in (("repos", f"{owner}/{repo}"), ("orgs", owner)):
        source = f"{name} Actions variable `{CI_VARIABLE}`"
        try:
            body = prbody.fetch_github_api(host, f"{scope}/{quote(name)}/{suffix}", report_forbidden=True)
        except prbody.Forbidden:
            return None, f"{source} returned HTTP 403. Check that the token has Actions variable read access."
        except prbody.NotSignedIn:
            return None, f"{host} isn't github.com and gh isn't signed in to it"
        except prbody.Unreachable as e:
            return None, f"{source} could not be read ({e})"
        if body is None:
            continue
        try:
            value = json.loads(body)["value"]
        except (ValueError, KeyError, TypeError):
            return None, f"{source} returned an invalid response"
        if not isinstance(value, str) or not value.strip() or len(value.splitlines()) != 1:
            return None, f"{source} has no usable version"
        return value.strip(), source
    return None, f"`{CI_VARIABLE}` was absent from both {owner}/{repo} and {owner} (HTTP 404)"


def version_notes(remote: tuple[str, str, str] | None) -> list[str]:
    pin, detail = ci_pin(remote)
    out = [f"- Installed aisignoff `{__version__}`."]
    if pin is None:
        out.append(f"- PR check version unknown. {detail.rstrip('.')}. "
                   "Confirm the CI pin before relying on this release's syntax.")
    elif pin == __version__:
        out.append(f"- PR check expects `{pin}` (match, from {detail}).")
    else:
        out.append(f"- **WARNING: PR check expects `{pin}` (mismatch, from {detail}).** "
                   "Use the pinned release and rerun this guide before declaring or recording.")
    return out


def resolve_base(root: Path, rev: str) -> str:
    sha = (history._git(root, "rev-parse", "--verify", "--quiet", "--end-of-options",
                        f"{rev}^{{commit}}", check=False) or "").strip()
    if not sha:
        raise GuideError(f"--base {rev!r} does not name a local commit")
    return sha


def _differences(target: Config, work: Config) -> list[str]:
    """What the working tree's settings change about the briefing."""
    changed = []
    if target.history != work.history:
        enabled = "enabled" if work.history.enabled else "disabled"
        changed.append(f"`[history]` settings (history {enabled} there)")
    if target.review_dir != work.review_dir:
        directory = f"`{work.review_dir}/`" if work.review_dir else "disabled"
        changed.append(f"the review folder ({directory} in the working tree)")
    if target.exclude != work.exclude:
        changed.append("`exclude`")
    return changed


def _implicit_target(root: Path, proposed: str | None) -> tuple[tuple[str, str] | None, str]:
    """(the ref and commit of the branch that a pull request would go into, "") without --base, or (None, why no
    branch can be selected). The branch is the one that origin or the CI event names, else the one that the committed
    settings of main or master name, else that branch itself. Its commit is the one check-pr binds to
    (history.target_snapshot). PROPOSED, the checkout's own setting, is the topic's
    word: it counts only where there is no main or master, and against a guess it leaves the target open."""
    known = history.known_default_branch(root)
    guesses = history.default_branch_names(root, None)
    name = guesses[0] if len(guesses) == 1 else proposed  # two guesses: neither branch exists
    if name is None:
        return None, "no local default branch could be resolved"
    for follow in (True, False):
        snapshot = history.target_snapshot(root, name)
        if snapshot is None:
            return None, f"there is no local copy of the default branch {name}"
        try:
            target = committed_config(root, snapshot[1])
        except ConfigError:
            return snapshot, ""  # the caller reports it
        configured = target.history.default_branch if target is not None else None
        landing = history.landing_branch(root, configured)
        if known:
            return (snapshot, "") if landing.agreed else (None, landing.why())
        if configured in (None, name):
            break
        if not follow:
            return None, f"SIGNOFF.toml of {name} names {configured} as the default branch"
        name = configured
    if configured is None and proposed not in (None, name):
        return None, f"{name} is only a guess, and the checkout's SIGNOFF.toml names {proposed}"
    return snapshot, ""


def repository_notes(root: Path, rev: str | None = None) -> tuple[list[str], str | None]:
    """Briefing on the applicable configuration and gate, with its active review folder."""
    snapshot = (rev, resolve_base(root, rev)) if rev is not None else None
    url = prbody.remote_url(prbody.git_toplevel(root), None)
    out = ["## This repository", ""]
    try:
        remote = prbody.repository_of(url) if url else None
    except prbody.BadRemote as e:
        remote = None
        out.append(f"- **WARNING: {e}.** Correct it with `git remote set-url`.")
    out += version_notes(remote)
    path = root / FILENAME
    work, unread = None, None
    try:
        data = read_toml(root)
        work = parse(data, path) if data is not None else None
    except ConfigError as e:
        unread = e
    # the settings are the target's, and the working copy only adds a note. Without a target that has any, implicitly
    # selected, what is wrong with the working copy is what there is to say
    here = None
    if rev is None and unread is not None:
        here = f"`SIGNOFF.toml` doesn't load: {unread}"
    elif rev is None and work is None:
        here = "No `SIGNOFF.toml` here: run this command in the repository's root, or pass `--root`."

    why = ""
    if snapshot is None:
        try:
            snapshot, why = _implicit_target(root, work.history.default_branch if work is not None else None)
        except history.HistoryError:
            why = "git can't read this repository"
    base = None
    config = work
    if snapshot is None and here is not None:
        return out + ["", here], None
    if snapshot is None:
        out.append(f"- **The target is unknown:** {why}. **Working-tree preview.** The settings and the gate below are "
                   "this checkout's, and the check before the merge can apply others. Fetch the target branch or select "
                   "an existing local commit with `--base REV`.")
    else:
        ref, base = snapshot
        out.append(f"- Target base: `{ref}` at `{base}`. Local refs can be behind CI. "
                   "Verify the target and use `--base REV` to select a different local snapshot.")
        try:
            config = committed_config(root, base)  # as the check before the merge reads it
            if config is None:
                return out + ["", here or "`SIGNOFF.toml` is absent from the target base. "
                              "Check the target before relying on repository policy."], None
        except ConfigError as e:
            return out + ["", f"`SIGNOFF.toml` of the target base doesn't load: {e}. "
                          "The check before the merge stops (exit 2)."], None
        if unread is not None:
            out.append(f"- The working tree's `SIGNOFF.toml` doesn't load: {unread}.")
        elif work is None:
            out.append("- The working tree has no `SIGNOFF.toml`.")
        else:
            changed = _differences(config, work)
            if changed:
                out.append("- Working-tree differences from the target base include " + ", ".join(changed) + ".")

    h = config.history
    source = "target base" if base else "working tree"
    out.append(f"- Configuration: `SIGNOFF.toml` from the {source}.")
    if h.enabled:
        out.append("- `[history]` is on, and pull requests land as a merge or squash commit: **the pull request "
                   "description declares the change**. A commit pushed to the default branch directly declares "
                   "itself.")
        if h.undeclared == "error" or h.require_trailers_since:
            out.append("- Every commit that lands lines on the default branch must declare them "
                       "(`undeclared = \"error\"` or `require-trailers-since`).")
    else:
        out.append("- No `[history]`: declarations are per file, in the `[[annotations]]` of `SIGNOFF.toml`.")
    if not h.enabled:
        out.append(f"- No AI review is recorded in a review folder here: a file's AI review is its annotation's in "
                   f"`{FILENAME}`, which a person writes. There is no gate.")
    elif config.review_dir:
        out.append(f"- The review folder is `{config.review_dir}/`: it holds the AI reviews, needs no declaration, and "
                   f"a change may only add files to it. `{FILENAME}` is the file a person signs off.")
    else:
        out.append("- **AI attestation is unavailable** because the review folder is disabled (`[review] dir = \"\"`).")
    if config.exclude:
        out.append(f"- Need no declaration (`exclude`): {', '.join(f'`{p}`' for p in config.exclude)}.")
    if h.enabled:
        if remote:
            out.append(f"- Organisation defaults use owner `{remote[1]}` on `{remote[0]}`, from the Git remote. "
                       "For a fork, verify the upstream target and use `aisignoff pr-body --remote upstream` "
                       "for its template.")
        out += gate_notes(root, base, remote)
    return out, config.review_dir if h.enabled else None


def gate_notes(root: Path, base: str | None, remote: tuple[str, str, str] | None) -> list[str]:
    out = ["", "## The gate", ""]
    try:
        rules = gate.load(root, base)
    except (gate.GateError, OSError, UnicodeError) as e:
        # as check-pr: a default that can't be read or understood is the host's state and stops the check; the
        # repository's own rules that can't be used (a required default that isn't found included) fail Candidate
        if isinstance(e, gate.DefaultUnreadable) and not isinstance(e, gate.DefaultMissing):
            then = "The check before the merge stops (exit 2)."
        else:
            then = ("Candidate fails (1) for every proposal with these rules; a pull request can repair "
                    f"{gate.FILE}.")
        return out + [f"**Gate unresolved.** {e}. {then}"]

    org_source = f"the organisation's {gate.ORG_FILE}"
    sources = rules.sources if rules else []
    if gate.FILE in sources:
        location = f"from base commit `{base}`" if base else "from the working tree preview"
        out.append(f"- Repository gate: `{gate.FILE}` {location}.")
    else:
        out.append("- Repository gate: none.")
    if org_source in sources and remote:
        out.append(f"- Organisation gate: `{remote[1]}/.github/{gate.ORG_FILE}` "
                   "(looked up independently of the installed release).")
    elif rules and rules.inherit is False:
        out.append("- Organisation lookup disabled by `inherit = false`.")
    elif remote is None:
        out.append("- Organisation gate: no remote identifies an owner.")
    elif remote[0] != "github.com" and not prbody.gh_signed_in(remote[0]):
        out.append(f"- Organisation gate: no default lookup on `{remote[0]}` without signed-in `gh`. "
                   "Optional inheritance uses the repository gate; required inheritance stops the check.")
    else:
        out.append("- Optional organisation gate returned HTTP 404. GitHub can also return 404 for a private file "
                   "that the token cannot read. The checks use the available rules unless inheritance is required.")
    if rules is None:
        return out + ["", "No gate rules apply. Name models as precisely as you can, with their version and vendor."]

    return out + [
        "",
        "Organisation models and rules come first when inheritance is enabled. Repository models replace matching "
        "entries, and repository rules follow organisation rules. The last matching rule of each kind counts. "
        "`inherit = false` skips the organisation lookup and `inherit = \"required\"` requires an organisation gate.",
        "",
        "The gate judges what this change declares for the lines it lands. Required AI review must come from the "
        "change's own independent review records.",
        "",
        "Before writing, check your model and effort against these rules. Name models in `Assisted-by` and "
        "`AI-Reviewed-by` as the ranking does. With no declared effort, the model's default effort counts, "
        "or its smallest tier when there is no default.",
        "",
        "**Your effort** is a setting of the tool that runs you. Claude Code sets `CLAUDE_EFFORT` for the "
        "commands you run. Codex uses `model_reasoning_effort` in its `config.toml` (in `$CODEX_HOME`, by "
        "default `~/.codex/`) or in the `-c model_reasoning_effort=...` it was started with. A workflow or "
        "person can set `AISIGNOFF_EFFORT` for any tool. Look it up and leave the effort out if you cannot find it.",
        "",
        gate.summary(rules, sources=True).rstrip("\n"),
    ]


def full(role: str, root: Path, base: str | None = None) -> str:
    notes, review_dir = repository_notes(root, base)
    heading, body = text(role, review_dir).split("\n\n", 1)
    return heading + "\n\n" + "\n".join(notes) + "\n\n" + body


def skill(role: str) -> str:
    """A Claude skill (SKILL.md) that hands over to the command and carries the guide as a fallback."""
    return (f"---\nname: aisignoff-{role}\ndescription: {json.dumps(SKILL_DESCRIPTIONS[role])}\n---\n\n"
            f"Prefer the live guide. Use the repository's CI-pinned release and run `aisignoff guide --role {role}` "
            "from the repository root to get its settings, gate and role instructions.\n\n"
            f"**Offline snapshot generated by aisignoff {__version__}.** Use this fallback when the live guide "
            "is unavailable. Refresh it with `aisignoff guide --skills`.\n\n" + text(role))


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
