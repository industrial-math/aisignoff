"""Command-line interface: aisignoff init | lint | report | annotate | attest | correct | gc | diff | badge | guide | pr-body | template."""
from __future__ import annotations

import argparse
import contextlib
import copy
import dataclasses
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
from collections import Counter, defaultdict
from pathlib import Path

from . import __version__, guide
from .config import FILENAME, VERSION, ConfigError, config_path, load, load_text
from .globbing import escape
from .history import fs_name, git_name
from .model import (AI, AI_REVIEWED, AIR, ASSISTED, FINDINGS, FINDINGS_AXIS, FINDINGS_LEVELS, FINDINGS_REVIEWS, GEN,
                    GENERATION, HUM, HUMAN, NO_FINDINGS, REPORT, REVIEWED, SEVERITIES, UNREVIEWED, Declaration,
                    counted_findings, counted_level, LEVEL_KEYS, counted_short, error_axes, findings_value, printable, validate)
from .project import Project, ProjectError, weighted_parts

SPEC_URL = "https://www.industrial-mathematics.org/aisignoff/levels/"  # what each level means and requires
AXIS_INFO = (  # key, short, title, levels, badge file, colour
    (GEN, "G", "Generation", GENERATION, "aisignoff-generation.json", "4063D8"),
    (HUM, "H", "Human review", HUMAN, "aisignoff-human-review.json", "389826"),
    (AIR, "A", "AI review", AI, "aisignoff-ai-review.json", "9558B2"),
)
FINDINGS_BADGE = "aisignoff-findings.json"


# exit codes: 0 fine, 1 lint found a problem, 2 the command couldn't run (usage, configuration, a file
# that can't be read or written), 3 an internal error (a bug in aisignoff)
EXIT_PROBLEMS, EXIT_USAGE, EXIT_INTERNAL = 1, 2, 3
DEFAULT_SKILLS = ".claude/skills"  # guide --skills without a folder: in the repository
ISSUES_URL = "https://github.com/industrial-math/aisignoff/issues"


class UsageError(Exception):
    pass


class ProposalRefusal(UsageError):
    """The known proposal is stale or dirty; it is not an input/usage failure."""


def write_text(path: Path, text: str) -> None:
    """Write TEXT as UTF-8, all or nothing: text that can't be encoded (a surrogate for a byte of a
    command-line argument or file name that isn't UTF-8) leaves the file as it was, and so does a write
    that fails half way (the new content goes to a temporary file that replaces the old one). A path that
    is no regular file (a named pipe) is written to as it is."""
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError as e:
        bad = text[e.start:e.end].encode("utf-8", "surrogateescape")
        raise UsageError(f"can't write {path.name}: the text isn't valid UTF-8 (the bytes {bad!r}, from a "
                         "command-line argument or a file name in another encoding)") from None
    target = path.resolve() if path.is_symlink() else path
    if target.exists() and not os.access(target, os.W_OK):
        raise PermissionError(13, "Permission denied", str(path))  # as writing it in place would fail
    if target.exists() and not target.is_file():  # a named pipe or a device: written to, never replaced
        with open(target, "wb") as fh:
            fh.write(data)
        return
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        if target.exists():
            shutil.copymode(target, tmp)
        else:
            os.chmod(tmp, 0o666 & ~_umask())
        os.replace(tmp, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


def _toml_str(s: str) -> str:
    # JSON string escapes are valid TOML basic-string escapes; DEL is the one control
    # character JSON leaves unescaped but TOML forbids.
    return json.dumps(s, ensure_ascii=False).replace("\x7f", "\\u007f")


def _toml_value(v) -> str:
    if isinstance(v, str):
        return _toml_str(v)
    return "[" + ", ".join(_toml_str(x) for x in v) + "]"


def _values(args) -> dict:
    values = {GEN: args.generation, HUM: args.human, AIR: args.ai}
    for key, items in ((ASSISTED, args.assisted_by), (REVIEWED, args.reviewed_by),
                       (AI_REVIEWED, args.ai_reviewed_by)):
        if items:
            for item in items:
                if not item.strip() or any(ord(c) < 32 or ord(c) == 127 for c in item):
                    raise UsageError(f"{key} values must be non-empty single-line text: {item!r}")
                if any(0xD800 <= ord(c) <= 0xDFFF for c in item):
                    raise UsageError(f"{key} values must be UTF-8 text: {item!r} has bytes in another encoding")
            values[key] = [i.strip() for i in items]
    report = getattr(args, "report", None)
    if report is not None:
        if values[AIR] not in FINDINGS_REVIEWS:
            raise UsageError("--report belongs to an independent AI review: give it with -a A1, A2 or A3")
        if not report.strip() or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in report):
            raise UsageError(f"--report must be a path or a URL, one line of UTF-8 text: {report!r}")
        values[REPORT] = report
    findings = getattr(args, "findings", None)
    if findings:
        if values[AIR] not in FINDINGS_REVIEWS:
            raise UsageError("--findings belongs to an independent AI review: give it with -a A1, A2 or A3")
        values[FINDINGS] = findings_value(findings)
    return {k: v for k, v in values.items() if v}


def _dynamic(root: Path) -> bool:
    """Whether the project works out its lines from git history ([history]): then SIGNOFF.toml never declares an AI
    review, and the gate checks what a change declares. Without it, its declarations are static: the annotations
    declare the files, all three levels, and nothing is checked against history."""
    try:
        return load(root).history.enabled
    except ConfigError as e:
        raise UsageError(str(e))


def _check_complete(values: dict, dynamic: bool = True) -> None:
    """A declaration a command writes into SIGNOFF.toml: with [history], its AI review is A0 without saying so (and
    never given); without it, an annotation declares all three levels."""
    if dynamic and {AIR, AI_REVIEWED, FINDINGS} & set(values):
        raise UsageError(f"with [history], {FILENAME} never declares an AI review: leave out -a, --ai-reviewed-by and "
                         "--findings (an AI review is recorded in a record file of the review folder, with "
                         "'aisignoff attest -a')")
    problems = validate(Declaration.from_mapping({AIR: "A0", **values} if dynamic else values,
                                                 source="command line"), gate=True)
    if problems:
        raise UsageError("incomplete declaration: " + "; ".join(problems))


def _gate_command_problems(root: Path, d: Declaration, paths: list[str | None], scope: str = "all",
                           axes: set[int] | None = None) -> list[str]:
    """What the gate's rules say about a declaration a command is about to write (annotate, attest, correct),
    for each path (None: the rules for "**"). The check before the merge is the binding one; here the rules
    are read as the work tree has them, and when they can't be read (the organisation's default offline),
    the command goes on with a note."""
    from .gate import GateError, check, load
    try:
        rules = load(Path(root).resolve(), None)
    except GateError as e:
        print(f"note: the gate's rules can't be read here ({e}); the check before the merge applies them",
              file=sys.stderr)
        return []
    if rules is None:
        return []
    out = []
    for path in paths:
        out += [p for p in check(rules, path, d, scope, axes) if p not in out]
    return out


def _open(root, committed: bool = False, snapshot: bool = False) -> Project:
    try:
        return Project(root, committed, snapshot=snapshot)
    except (ConfigError, ProjectError) as e:
        raise UsageError(str(e))


def _results(project: Project):
    try:
        return project.results()
    except ProjectError as e:
        raise UsageError(str(e))


# ---------------------------------------------------------------- init
def cmd_init(args) -> int:
    root = Path(args.root)
    if not root.is_dir():
        raise UsageError(f"project root {root} is not a directory")
    target = root / FILENAME
    if target.exists() or target.is_symlink():  # a link, dangling too: never written through
        raise UsageError(f"{target} already exists")
    lines = [
        "# AI declarations for this repository: generation (G0-G3), human review (H0-H3)",
        "# and AI review (A0-A3).",
        f"# Scheme: {SPEC_URL}",
        "# The LAST annotation that matches a file wins. With [history], the commits that wrote",
        '# a line win over it unless the matching annotation sets precedence = "override".',
        f"version = {VERSION}",
        "",
        '# exclude = ["docs/build/**"]   # files that need no declaration (the review folder,',
        "# reviews/, needs none by itself)",
        "",
        "# Independent AI reviews and findings are recorded in review-folder files, not messages.",
        '# Use aisignoff attest with --findings for the reviewer\'s highest severity.',
        "# The reviewer only reviews; the finding is recorded, blocks nothing, and reports show it as",
        "# the findings level of the lines the review covered (F0-F3, F- for no independent review).",
        "",
    ]
    if args.history:
        lines += [
            "# Line-level declarations from git history: each line takes the levels of the commit that",
            '# wrote it (its "AI-Generation:" ... lines, or its pull request\'s template), and the',
            "# annotations below are the baseline for lines whose commit declares nothing.",
            "[history]",
            "enabled = true",
            '# undeclared = "error"                 # every commit on the default branch must declare its lines',
            '# require-trailers-since = "<commit>"  # ... from this commit on',
            '# ai-reviews-since = "<commit>"        # AI reviews recorded up to this commit count for nothing',
            "",
        ]
    given = [args.generation, args.human]
    if any(given) or args.ai:
        if not all(given):
            raise UsageError("give --generation and --human together, or neither")
        values = _values(args)
        if not args.history and AIR not in values:
            values[AIR] = "A0"  # static: the annotation declares all three levels; no AI review unless -a says one
        _check_complete(values, dynamic=args.history)
        lines += ["# Default for everything", "[[annotations]]", 'path = "**"']
        lines += [f"{k} = {_toml_value(v)}" for k, v in values.items()]
    else:
        alone = [flag for flag, v in (("--assisted-by", getattr(args, "assisted_by", None)),
                                      ("--reviewed-by", getattr(args, "reviewed_by", None)),
                                      ("--ai-reviewed-by", getattr(args, "ai_reviewed_by", None)),
                                      ("--findings", getattr(args, "findings", None))) if v]
        if alone:
            raise UsageError(f"{', '.join(alone)} goes with the levels: give --generation, --human and --ai as well")
        lines += [
            "# Example:",
            "# [[annotations]]",
            '# path = "**"',
            '# AI-Generation = "G0"',
            '# Human-Review = "H2"',
            '# Reviewed-by = "Jane Doe"',
        ]
    if not args.no_agents_md:
        guide.check_pointer_files(root)  # before SIGNOFF.toml is written: init does all or nothing
    from .gate import FILE as GATE_FILE
    gate_file = root / GATE_FILE
    write_gate = args.history and not gate_file.exists()  # the gate needs [history]: static mode has none
    if write_gate:
        # before SIGNOFF.toml is written, so that init does all or nothing: its folder must be a folder
        gate_file.parent.mkdir(parents=True, exist_ok=True)
    write_text(target, "\n".join(lines) + "\n")
    print(f"Created {target}")
    if write_gate:
        # the gate's rules, with the catch-all rules every gate needs; the models come from the organisation's default
        from .gate import init_text
        text, note = init_text(root)
        write_text(gate_file, text)
        print(f"Created {gate_file}")
        if note:
            print(f"note: {note}")
    if not args.no_agents_md:
        for message in guide.point_agents(root):
            print(message)
    return 0


# ---------------------------------------------------------------- guide
def cmd_guide(args) -> int:
    root = Path(args.root)
    if not (args.role or args.skills or args.agents_md):
        raise UsageError("give --role dev or --role review (or --skills, --agents-md)")
    if args.base is not None and not args.role:
        raise UsageError("--base needs --role")
    briefing = guide.full(args.role, root, args.base) if args.role else None
    if args.skills or args.agents_md:
        if not root.is_dir():
            raise UsageError(f"project root {root} is not a directory")
        if args.agents_md:
            for message in guide.point_agents(root) or ["AGENTS.md is up to date"]:
                print(message)
        if args.skills:
            # the default is the repository's .claude/skills; a folder given is where it says, from here
            directory = root / DEFAULT_SKILLS if args.skills is True else Path(args.skills)
            for path in guide.write_skills(directory):
                print(f"Wrote {path}")
    if briefing is not None:
        print(briefing, end="")
    return 0


# ---------------------------------------------------------------- pr-body
def cmd_pr_body(args) -> int:
    from . import prbody
    root = Path(args.root)
    if not root.is_dir():
        raise UsageError(f"project root {root} is not a directory")
    try:
        login = prbody.responsible_login(args.responsible) if args.responsible else None
        template, note = prbody.find(root, args.template, args.remote, args.offline)
    except prbody.PrBodyError as e:
        raise UsageError(str(e))
    if template is None:
        print(f"aisignoff pr-body: {note}; printed the declaration in \"Key: value\" lines instead", file=sys.stderr)
        text = prbody.FALLBACK
    else:
        print(f"aisignoff pr-body: {note}", file=sys.stderr)
        text = template.text if template.text.endswith("\n") else template.text + "\n"
    if args.model:
        # the agent's own model boxes, ticked and with the effort it runs with: nothing to edit by hand
        try:
            text, notes = prbody.with_models(text, args.model, (args.effort or "").strip().lower() or
                                             prbody.effort_from_environment())
        except prbody.PrBodyError as e:
            raise UsageError(str(e))
        for note in notes:
            print(f"aisignoff pr-body: {note}", file=sys.stderr)
    bot = args.bot or login is not None
    if not bot and not args.offline:
        account, bot = prbody.gh_account()
        if bot:
            print(f"aisignoff pr-body: gh is signed in as {account or 'a GitHub App'}, a bot account", file=sys.stderr)
    if bot:
        new = prbody.with_responsible(text, login)
        if new != text and login is None:
            print(f"aisignoff pr-body: a pull request opened by a bot names the human who reviews it: replace "
                  f"\"{prbody.RESPONSIBLE_PLACEHOLDER}\" on the \"Responsible person\" line with their login "
                  "(or pass --responsible LOGIN)", file=sys.stderr)
        text = new
    print(text, end="")
    return 0


# ---------------------------------------------------------------- template
def cmd_template(args) -> int:
    from .gate import load, template
    root = Path(args.root)
    if not root.is_dir():
        raise UsageError(f"project root {root} is not a directory")
    rules = load(root.resolve(), None)
    if rules is None:
        raise UsageError("there is no gate ranking here (.github/aisignoff-gate.toml, or the organisation's default "
                         "aisignoff/gate.toml in its .github repository) to take the models from")
    text = template(rules)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        write_text(out, text)
        print(f"Wrote {out}")
    else:
        print(text, end="")
    return 0


# ---------------------------------------------------------------- lint
def _declared(args):
    """The declaration of the change that isn't on the default branch yet, from --declare-from
    (a pull request description, read as its merge or squash commit's message will be) or from
    the level options. None: there is none."""
    if _pr(args).read:
        return _pr(args).pieces
    values = _values(args)
    if args.declare_from is None:
        if args.author:
            raise UsageError("--author needs --declare-from")
        return Declaration.from_mapping(values, "declared for this change") if values else None
    if values:
        raise UsageError("give --declare-from or the level options, not both")
    from .history import form_conflicts, message_ai_review_problems, parse_message, with_owner_ai
    try:
        if args.declare_from != "-":
            # as bytes, as git stores a message: no newline translation (a lone carriage return breaks no line)
            text = Path(args.declare_from).read_bytes().decode("utf-8")
        else:  # UTF-8 whatever the locale, as a file
            stream = getattr(sys.stdin, "buffer", None)
            text = stream.read().decode("utf-8") if stream is not None else sys.stdin.read()
    except (OSError, UnicodeDecodeError) as e:
        raise UsageError(f"cannot read {args.declare_from}: {e}")
    from .pullrequest import reviewer
    text = text.replace("\r\n", "\n")
    name, problems, notes = reviewer(text, args.author or "")
    # the check before the merge. The description declares generation and human review; its AI review is A0, which
    # the "self" records the change adds raise (0.37.0): what it gives of an AI review is an error
    _pr(args).unnamed = problems  # who answers for a bot's pull request: needed also where no level is
    pieces, both = parse_message(text, name, "the pull request description")
    from .history import unread_names
    problems = problems + [f"its {key} line isn't read next to ticked level boxes, which declare: give the name in "
                           "the boxes, or declare with key lines only" for key in unread_names(text)]
    problems = problems + message_ai_review_problems(text)
    from .history import doubled_forms
    # one form per axis: the two can agree here and differ once landed, where the boxes name the commit's author
    problems = problems + [f"it gives {key} both as a key line and as a ticked box: use one form"
                           for key in doubled_forms(text, name)]
    # key lines next to ticked boxes: an error of each axis they give differently, as in history
    pieces = form_conflicts(pieces, both, text, name, "the pull request description")
    from .pullrequest import is_bot
    human = pieces.get(1)
    if human is not None and any(is_bot(n) for n in human.names):
        problems = problems + [f"Reviewed-by names a bot account ({', '.join(n for n in human.names if is_bot(n))}): "
                               "the responsible human is a person"]
    elif human is not None and args.author and is_bot(args.author) and not problems \
            and not any(re.search(rf"(?<![\w.-])@?{re.escape(name)}(?![\w.-])", n, re.I) for n in human.names):
        # a pull request opened by a bot: its human review is the responsible person's. "Key: value" lines land as
        # written, so they must name that person themselves, for the result after the merge to be this one
        problems = problems + [f"the pull request was opened by {args.author}: Reviewed-by names the responsible "
                               f"person, @{name} (found: {', '.join(human.names)})"]
    pr = _pr(args)
    pieces = with_owner_ai({i: dataclasses.replace(p, kind="declared") for i, p in pieces.items()},
                           "the pull request description", "declared")
    pr.pieces, pr.problems, pr.notes, pr.read = pieces, problems, notes, True
    return pieces


@dataclasses.dataclass
class _PullRequest:
    """What lint and report --declare-from read of a pull request, kept for the steps after: its description
    (_declared), the base branch's rules (_load_base_rules) and the merge base (_history_results)."""
    read: bool = False  # the description has been read
    pieces: dict = dataclasses.field(default_factory=dict)  # axis -> Piece
    problems: list = dataclasses.field(default_factory=list)
    notes: list = dataclasses.field(default_factory=list)
    unnamed: list = dataclasses.field(default_factory=list)  # of the problems: a bot's that names no responsible human
    rules: object = None  # pullrequest.BaseRules of --base
    merge_base: str | None = None
    binding: bool = False
    proposed_gate_problems: list[str] | None = None


def _pr(args) -> _PullRequest:
    if getattr(args, "pr", None) is None:
        args.pr = _PullRequest()
    return args.pr


def _load_base_rules(project: Project, args) -> None:
    """SIGNOFF.toml of the branch the change goes into (--base), and which of its protected settings the change
    alters (pullrequest.base_rules): that is refused unless --allow-protected-change lets the change alter them."""
    from .pullrequest import base_rules
    try:
        rules = _pr(args).rules = base_rules(project.root, args.base, project.config, _pr(args).merge_base or args.base,
                                               _pr(args).binding)
    except ConfigError as e:
        raise UsageError(str(e))
    if not getattr(args, "split", False) and rules.config is not None and rules.config.history.enabled and project.config.history.enabled:
        # which branch is the default one is the base branch's word, never the change's: a change that names another
        # (a protected [history] change) would otherwise decide whether it goes into the default branch at all
        project.config.history.default_branch = rules.config.history.default_branch
    if rules.config is not None and rules.config.history.enabled and 'precedence = "override"' not in rules.changed:
        # which files an override covers, as the annotations decide it (the last that matches wins): reordering or
        # editing ordinary annotations can uncover or shadow an override as well
        def covered(config, f):
            a = config.match(f)
            return a is not None and a.precedence == "override"
        if any(covered(rules.config, f) != covered(project.config, f) for f in project.files()):
            rules.changed.append('precedence = "override"')


def _prepare_binding_legacy(args) -> tuple[Project | None, list[str]]:
    """Pin the target before reading the proposal. A preview must be identified by the caller or CI."""
    from .history import (QUEUE_REF, _commit, _git, check_git, default_branch_names, default_tip, is_merge_preview,
                          known_default_branch)
    from .config import committed_config
    from .pullrequest import proposal_problem

    preview = args.preview_topic
    if preview is not None and (not args.base or args.declare_from is None):
        raise UsageError("--preview-topic needs --base and --declare-from")
    if args.declare_from is None or not args.base or args.landed or os.environ.get("GITHUB_REF", "").startswith(QUEUE_REF):
        return None, []
    root = Path(args.root).resolve()
    head, base = _commit(root, "HEAD"), _commit(root, args.base)
    if base is None or head is None:
        raise UsageError(f"can't read HEAD or the target {args.base} as a commit: fetch the target and topic")
    old = committed_config(root, base)
    project = _open(root, snapshot=True)
    # Who names the default branch: origin or the event, then the committed target's setting, then a guess.
    # A proposal cannot select the authority deciding whether its own adoption is checked.
    known, configured = known_default_branch(root), old.history.default_branch if old is not None else None
    names = {known or configured} if known or configured else set(default_branch_names(root, None))
    target = default_tip(root, known or configured)
    agreed = bool(known or configured)  # False: the target is a guess, or its two names are different commits
    if known and configured and configured != known:
        # Two names of one commit are no disagreement: a change may correct the setting.
        agreed = target is not None and any(_commit(root, f"refs/{kind}/{configured}") == target
                                            for kind in ("heads", "remotes/origin"))
        if agreed:
            names.add(configured)
    if preview is not None and target == head:
        # A preview can be attached to the local default branch. The independently
        # fetched remote tip identifies its target when the selected base reaches it.
        current = (_git(root, "symbolic-ref", "-q", "HEAD", check=False) or "").strip()
        if current in {f"refs/heads/{name}" for name in names}:
            branch = current.removeprefix("refs/heads/")
            remote = _commit(root, f"refs/remotes/origin/{branch}")
            if remote and remote != head and (remote == base or
                    _git(root, "merge-base", remote, base, check=False) == base + "\n"):
                target = remote
    if old is None and project.config.path is None and (target is None or committed_config(root, target) is None):
        return project, []
    if target is None:
        raise UsageError("can't find the default branch tip: fetch it before checking the proposal")
    if base == target and project.config.history.enabled and project.config.history.default_branch:
        if project.config.history.default_branch not in names:
            return project, ["the candidate's default branch differs from the independently selected landing branch"]
    if _git(root, "merge-base", target, base, check=False) != base + "\n":
        # A PR into another branch declares nothing. That exemption needs a default branch that is known:
        # with a wrong one, every check would look like a stacked PR and pass.
        if agreed:
            return None, []
        how = (f"origin or the CI event names {known}, and SIGNOFF.toml of the target names {configured}"
               if known and configured else f"{' or '.join(sorted(names))} is only a guess")
        raise UsageError(f"can't tell whether --base {args.base} is the default branch or another one: {how}. Name "
                         "the default branch with 'git remote set-head origin --auto' or with default-branch in "
                         "[history] of the target's SIGNOFF.toml; where both name it, they must agree")
    args.base = target
    _pr(args).binding = True

    # Read required inputs before returning a refusal. In particular every kind of change into
    # a history-mode base needs its gate, even a stale proposal or one that disables history.
    _declared(args)
    current = old if base == target else committed_config(root, target)
    if current is not None and current.history.enabled:
        from .gate import load
        load(root, target)
    if project.config.history.enabled or (current is not None and current.history.enabled):
        check_git()
        if _git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
            raise UsageError("this is a shallow clone: fetch the whole history before checking the proposal")
    if project.config.history.enabled:
        from .history import ignored_revs
        ignored_revs(root, project.config.history.ignore_revs_file, [], tip=head)
        _committed_records(project)

    topic = _commit(root, preview) if preview is not None else None
    if preview is not None and topic is None:
        raise UsageError(f"can't read the expected preview topic {preview} as a commit: fetch the topic")
    if base != target:
        return project, ["the target moved: --base does not name its current tip. Fetch the target, take it in "
                         "(merge or rebase) and check again. For a merge preview, make it on a detached checkout "
                         "of the freshly fetched target"]
    if topic is None and is_merge_preview(head):
        return project, ["the preview is ambiguous without an independently fetched topic. Pass --preview-topic and "
                         "refresh the preview from the current target and topic"]
    problem = proposal_problem(root, target, head, topic)
    if problem:
        return project, [problem]

    project.proposal_topic = topic
    _load_base_rules(project, args)
    pr = _pr(args)
    if project.config.history.enabled and (current is None or not current.history.enabled):
        # The target still judges adoption. Check both sets of rules before refusing dirty inputs.
        from .gate import committed_file, load
        load(root, target)
        pr.proposed_gate_problems = _gate_change_problems(project, committed_file(root, head))
    elif pr.rules.gate and args.allow_protected_change:
        pr.proposed_gate_problems = _gate_change_problems(project, pr.rules.gate_text)
    problems = []
    if _git(root, "status", "--porcelain", "--untracked-files=no", "--ignore-submodules=dirty"):
        problems.append("the binding check needs a clean checkout: commit or restore changes to tracked inputs "
                        "and check again")
    return project, problems



def _prepare_binding(args) -> tuple[Project | None, list[str]]:
    if not getattr(args, "split", False):
        return _prepare_binding_legacy(args)
    """Pin the target before reading the proposal. A preview must be identified by the caller or CI."""
    from .history import QUEUE_REF, _commit, _git, check_git, default_tip
    from .config import committed_config
    from .pullrequest import proposal_problem

    preview = args.preview_topic
    if preview is not None and (not args.base or args.declare_from is None):
        raise UsageError("--preview-topic needs --base and --declare-from")
    if args.declare_from is None or not args.base or args.landed or os.environ.get("GITHUB_REF", "").startswith(QUEUE_REF):
        return None, []
    proposal = args.proposal
    root, head, base, target = proposal.root, proposal.head, proposal.base, proposal.base
    old = committed_config(root, base)
    project = _open(root, snapshot=True)
    project.candidate_policy = True
    project.use_cache = False  # A binding verdict must not trust a cache supplied with the change.
    if project.config.history.enabled and project.config.review_dir:
        top = Path(_git(root, "rev-parse", "--show-toplevel").rstrip("\n"))
        folder = (root / project.config.review_dir).relative_to(top).as_posix()
        # A review folder is excluded from declarations. Keep common host workflow
        # and action directories outside it even if protection is not required.
        for path in (f".{host}/{kind}" for host in ("github", "gitlab", "forgejo", "gitea")
                     for kind in ("workflows", "actions")):
            if folder == path or folder.startswith(path + "/") or path.startswith(folder + "/"):
                return project, [f"the review folder {folder}/ overlaps host configuration {path}"]
    if project.config.history.enabled and project.config.history.default_branch:
        if project.config.history.default_branch != proposal.branch:
            return project, ["the candidate's default branch differs from the independently selected landing branch"]
    args.base = base
    _pr(args).binding = True

    if base == head:
        raise UsageError("target and candidate are the same commit: provide an independently fetched target")

    # Read required inputs before returning a refusal. In particular every kind of change into
    # a history-mode base needs its gate, even a stale proposal or one that disables history.
    _declared(args)
    current = old if base == target else committed_config(root, target)
    if project.config.history.enabled or (current is not None and current.history.enabled):
        check_git()
        if _git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
            raise UsageError("this is a shallow clone: fetch the whole history before checking the proposal")
    if project.config.history.enabled:
        from .history import ignored_revs
        ignored_revs(root, project.config.history.ignore_revs_file, [], tip=head)
        _committed_records(project)

    topic = proposal.topic if preview is not None else None

    project.proposal_topic = topic
    _load_base_rules(project, args)
    pr = _pr(args)
    if project.config.history.enabled:
        # Candidate policy must be usable even for a review-only change or initial adoption.
        from .gate import FILE as GATE_FILE, committed_file
        from .pullrequest import _entry_at
        gate_entry = _entry_at(root, head, GATE_FILE)
        if gate_entry is not None and gate_entry[0] not in ("100644", "100755"):
            return project, [f"the candidate's {GATE_FILE} must be a regular file"]
        pr.proposed_gate_problems = _gate_change_problems(project, committed_file(root, head))
        if pr.proposed_gate_problems:
            return project, pr.proposed_gate_problems
    problems = []
    if _git(root, "status", "--porcelain", "--untracked-files=no", "--ignore-submodules=dirty"):
        problems.append("the binding check needs a clean checkout: commit or restore changes to tracked inputs "
                        "and check again")
    return project, problems


def _default_base(project: Project, args) -> None:
    """The check of a pull request is against the branch it goes into: without --base, the default branch as lint
    finds it, so that the rules of that branch (its protected settings, the add-only records) are never skipped."""
    if args.declare_from is None or args.base or getattr(args, "landed", False):
        return
    from .history import default_tip
    tip = default_tip(project.root, project.config.history.default_branch)
    if tip:
        args.base = tip


def _landed_chain(project: Project) -> list[str]:
    """The commits that land lines, as lint reads them: the first-parent history of the default branch (HEAD when
    it is checked out, else its tip), so that attest --commit and correct write no entry that lint then refuses."""
    from .history import default_tip
    tip = default_tip(project.root, project.config.history.default_branch) or "HEAD"
    return (_git_out(project.root, "rev-list", "--first-parent", tip) or "").split()


def _history_results(project: Project, args, quiet: bool = False):
    """The results as lint and report see them: with the change that hasn't landed declared from
    --declare-from (from --base on), or with HEAD as a commit of the default branch (--landed). QUIET: the caller
    shows the warnings (lint)."""
    declared = _declared(args)
    if getattr(args, "allow_protected_change", False) and not args.base:
        raise UsageError("--allow-protected-change needs --base")
    base = None
    if args.landed and declared is not None:
        raise UsageError("--landed says that nothing is waiting for a pull request: it can't go with --declare-from")
    if declared is not None and project.config.history.enabled:
        if not _pr(args).binding:
            _committed_records(project)
    elif project.config.unread_records:
        raise UsageError(project.config.unread_records[0])
    if args.base:
        if declared is None:
            raise UsageError("--base needs --declare-from")
        from .diff import DiffError, merge_base
        try:
            base = args.base if _pr(args).binding else merge_base(project.root, args.base)
        except DiffError as e:
            raise UsageError(str(e))
        _pr(args).merge_base = base
        if _pr(args).rules is None:
            _load_base_rules(project, args)
    project.landed = args.landed
    try:
        return project.results(declared=declared, base=base, quiet=quiet)
    except ProjectError as e:
        raise UsageError(str(e))


def _committed_records(project: Project) -> None:
    """The check before the merge works on commits: the record files of the review folder are read as HEAD has them,
    as their content is (contract 4.4.3), so that a record file that isn't committed, or a change of one that isn't,
    doesn't count; a note names each."""
    from .config import committed_review_records
    try:
        records, differ = committed_review_records(project.root, project.config, strict=project.candidate_policy)
    except ConfigError as e:
        raise UsageError(str(e))
    project.config.review_attestations = records
    from .history import check_hash_widths
    check_hash_widths(project.root, project.config)  # an unusable input stops the check before it refuses anything
    committed = {a.filename for a in records}
    for name in differ:
        what = ("has changes that aren't committed: the check before the merge reads it as committed"
                if name in committed else "isn't committed: the check before the merge reads the record files of the "
                "commits, so its entries don't count")
        project.config.notes.append(f"{name} {what}")


def _repository_problems(project: Project, results=None) -> list[str]:
    """What lint reports about the repository rather than a file (a record that names no commit, a setting, no files
    at all): in report --json as "problems", so that a consumer of the JSON sees what makes lint fail."""
    found = [printable(p) for p in project.history_problems]
    if results is not None and not results:
        found.append("no files found")
    return found


def _print_errors(results, max_files: int, file=None) -> None:
    by_error = defaultdict(list)
    for r in results:
        for e in r.errors:
            by_error[e].append(r.path)
    for error, paths in sorted(by_error.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        print(f"✗ {printable(error)}: {len(paths)} file(s)", file=file)
        for p in paths[:max_files]:
            print(f"    {printable(p)}", file=file)
        if len(paths) > max_files:
            print(f"    … and {len(paths) - max_files} more", file=file)


def _waiting(results) -> str | None:
    """A note about the lines that wait for their pull request's declaration, if there are any."""
    waiting = sum(p.lines for r in results for p in r.parts or () if p.advisory and p.errors)
    if not waiting:
        return None
    return (f"{waiting} line(s) that aren't on the default branch yet are not fully declared: the pull request "
            "that lands them declares them (--declare-from reads its description)")


def _change_files(project: Project, base) -> set[str] | None:
    """The files a change adds or modifies since BASE, as the history read them when it has that base."""
    from .pullrequest import change_files
    history = project.history
    if history is not None and history.base == base:
        return history._change_files()
    if project.snapshot:
        from .pullrequest import committed_change_files
        return committed_change_files(project.root, base)
    return change_files(project.root, base)


def _gate_file_problems(project: Project, gate_rules, declaration, base) -> list[str]:
    """The gate's path rules for the files a change adds or modifies that aren't resolved line by line (no
    [history], or an annotation with precedence = "override"): the description declares them as a whole, so each
    is checked with its path's rules, as a line of it would be."""
    from .gate import check
    out = []
    for rel in _whole_files(project, base):
        annotation = project.config.match(rel)
        # an override declares its file A0 as a whole (contract 5, step 1): it is judged for generation and human
        # review only, so neither min-ai nor the reviewers of other files' "self" records judge it
        overridden = annotation is not None and annotation.precedence == "override" and project.history_used
        out += [f"{rel}: {p}" for p in check(gate_rules, rel, declaration, axes={0, 1} if overridden else None)]
    return out


def _lands_lines(project: Project, base) -> bool:
    """Whether a change lands a line (or unit) that needs a declaration: one the history resolves as the change's, or
    one of a file the description declares as a whole (_whole_files). The review folder's files need none."""
    history = project.history
    if history is None:
        return True
    if any(o[0] == "pending" for origins in list(history.origins.values()) for o in origins):
        return True
    return bool(_whole_files(project, base))


def _landing_files(project: Project):
    """The population of the preview, including its overridden files and visible new files."""
    from .landing import landing_files
    history = project.history
    if history is None:
        return ()
    paths = set(project.files())
    changes = {**{p: (None, [], []) for p in paths - history.base_blobs.keys()}, **history.changes}

    def owns_line(path):
        origins = history.origins.get(path)
        if origins is None:  # an override is still part of the landing population
            origins = history.line_origins(path)
        return any(origin[0] == "pending" for origin in origins)

    return landing_files(project.config, project.config.review_dir, changes, paths=paths, owns_line=owns_line)


def _whole_files(project: Project, base) -> list[str]:
    """The files a change adds or modifies that the description declares as a whole (_gate_file_problems)."""
    files = _change_files(project, base)
    if not files:
        return []
    prefix = (_git_out(project.root, "rev-parse", "--show-prefix", strip=False) or "").rstrip("\n")
    out = []
    for name in sorted(files):
        if not name.startswith(prefix):
            continue
        rel = name[len(prefix):]
        if rel == FILENAME or project.config.is_excluded(rel):
            continue
        annotation = project.config.match(rel)
        if project.history_used and not (annotation is not None and annotation.precedence == "override"):
            continue  # resolved line by line: each line is checked with its path's rules
        out.append(rel)
    return out


def _gate_annotation_problems(project: Project, gate_rules, base) -> list[str]:
    """The files whose annotation a change adds, edits, deletes or reorders: each file that SIGNOFF.toml declares
    differently than on the base branch is declared anew by the annotation that matches it now, and checked with
    the gate's rules for its path (an annotation the file had on the base branch already is history). Deleting or
    moving an annotation hands its files to another one, which is checked as if the change had written it. An
    annotation that matches no file yet is checked as written."""
    from .gate import judge
    if project.config.path is None or not base:
        return []
    history = project.history
    if history is not None and history.base == base:
        before = history.base_config()  # read once, as the history has it
    else:
        text = _git_out(project.root, "show", f"{base}:./{FILENAME}", strip=False)
        before = None
        if text is not None:
            try:
                before = load_text(text, Path(FILENAME))
            except ConfigError:
                pass

    def key(a):
        return None if a is None else (a.paths, a.precedence, repr(sorted(a.values.items())))

    out = []

    # with [history], an annotation declares generation and human review only: its AI review is A0, which no
    # annotation can raise, so the gate's min-ai isn't the annotation's to meet (it is the lines' reviews')
    axes = {0, 1} if project.config.history.enabled else None

    def add(a, path, *, pattern=False):
        lookup = None if pattern and path == "**" else path
        errors = judge(a.declaration(), gate_rules, lookup, axes=axes)
        out.extend(f"{FILENAME} [[annotations]] {a.index} ({path}): {e}"
                   for e in errors if not e.startswith("missing "))
    files = project.files()
    old = {key(a) for a in before.annotations} if before is not None else set()
    for f in files:
        a = project.config.match(f)
        if a is None:
            continue  # resolved without an annotation: from history, or undeclared, which lint reports
        if before is not None and key(before.match(f)) == key(a):
            continue
        add(a, f)
    for a in project.config.annotations:
        if key(a) not in old and not any(a.matches(f) for f in files):
            for path in a.paths:
                add(a, path, pattern=True)
    return out


def _removed_entry_problems(project: Project, base_config, *, conservative: bool = False) -> list[str]:
    """The [[commits]] and [[attestations]] entries of the base branch's SIGNOFF.toml that a change removes: a
    record is add-only, like the files of the review folder, unless it covers no line any more (aisignoff gc),
    since removing it would change the levels of the lines it covers (a correction gone puts a commit's message
    back, an attestation gone its review)."""
    history = project.history
    if base_config is None or (history is None and not conservative):
        return []
    from .history import match_in_order
    left = []
    for kind in ("attestations", "commits"):
        left += match_in_order(getattr(base_config, kind), getattr(project.config, kind))[1]
    out = []
    for e in left:
        if history is None:
            out.append(f"the change removes {FILENAME} {_describe_entry(e)} while leaving history mode: "
                       "its coverage cannot be established; keep it or remove it in a separate eligible cleanup")
            continue
        if not history.covers_lines(e, FILENAME):  # as gc decides
            continue
        out.append(f"the change removes {FILENAME} {_describe_entry(e)}, which still covers lines: a record is "
                   "add-only (correct it with a new entry; 'aisignoff gc' removes the ones that cover no line)")
    return out


def _pull_request(project: Project, args) -> dict | None:
    """With --declare-from: the pull request's declaration as its description gives it, and what is
    wrong with it. The description must be complete on its own, also when the change has no lines to
    declare (such as one that changes only SIGNOFF.toml) and in a repository without SIGNOFF.toml,
    and the change can't alter the rules of the branch it goes into."""
    split = getattr(args, "split", False)
    if args.declare_from is None:
        return None
    from .history import combine
    from .pullrequest import description_problems, review_folder_changes, self_record_problems, self_review
    pr = _pr(args)
    if not pr.read:
        _declared(args)
    rules = pr.rules
    out = {"applies": True, "declaration": combine([pr.pieces.get(i) for i in range(3)]), "problems": [],
           "notes": list(pr.notes), "findings": None}
    if project.history is not None and project.history.declared is None:
        out["applies"] = False  # it doesn't go into the default branch: the pull request that lands it there declares it
        if rules is not None and rules.config is not None and rules.changed \
                and not split and not getattr(args, "allow_protected_change", False):
            # its protected settings are still the base branch's to change
            out["problems"].append(f"the change alters {', '.join(rules.changed)} in {FILENAME}, which only the branch "
                                   "it goes into sets: commit it there directly, or let the check pass it with "
                                   "--allow-protected-change")
        return out
    base = pr.merge_base or (project.history.base if project.history else None)
    against = getattr(args, "base", None) or (project.history.default_tip if project.history else None) or base
    base_dynamic = rules is not None and rules.config is not None and rules.config.history.enabled
    base_dir = rules.config.review_dir if base_dynamic else ""
    dynamic = project.config.history.enabled
    from .pullrequest import ReviewFolderChange, maintenance_problems
    folder = (review_folder_changes(project.root, base, base_dir, _dead_record_file(project, base),
                                    topic=project.proposal_topic)
              if (dynamic or base_dynamic) and base else ReviewFolderChange())
    review_only, problems = folder.review_only, list(folder.problems)
    if base and rules is not None:
        problems += maintenance_problems(project.root, base, rules, project.config, folder.moved, isolate=not split)
    from .config import SELF
    added = set(folder.added)
    records = [a for a in project.config.review_attestations if a.filename in added]
    if folder.outside:
        # a change records only its own review, commit = "self", added to it by its reviewer: a review of anything
        # else goes into a pull request of its own, which lands no line that the record could be mistaken for
        more = f" and {len(folder.outside) - 1} more" if len(folder.outside) > 1 else ""
        for a in records:
            if a.commit != SELF:
                problems.append(f"{a.filename} [[attestations]] entry {a.index} names "
                                f"{'the content of ' + a.path if a.blob else 'commit ' + a.commit[:12]}, and the "
                                f"change also changes {folder.outside[0]}{more}: a change adds only the record of its "
                                f"own review (commit = \"{SELF}\"); a review of other content goes into a pull request "
                                f"of its own, which only adds files to the review folder ({project.config.review_dir}/)")
        # a "self" entry names the file it reviewed and that file's content as reviewed: the change must still land
        # that content, whatever happened to the branch since
        problems += self_record_problems(project.root, base, records, project.config)
    else:
        for a in records:
            if a.commit == SELF:
                problems.append(f"{a.filename} [[attestations]] entry {a.index} names commit = \"{SELF}\", but this "
                                "pull request only adds files to the review folder, so the commit that lands it lands "
                                "no line: name the commit it reviewed by its full hash ('aisignoff attest --commit')")
    # the change's AI review as a whole, shown with the description: the lowest over the files in which it lands lines
    # of their "self" reviews (a file without one, or no line at all: A0, 0.46.0). The gate judges the lines, each with
    # the change's own entries that cover it (history), never this whole against a minimum
    summary, findings = self_review(records, pr.pieces.get(2), lambda: _landing_files(project))
    out["declaration"] = combine([pr.pieces.get(0), pr.pieces.get(1), summary])
    out["findings"] = findings
    declaration = combine([pr.pieces.get(i) for i in range(3)])
    if dynamic and summary and not review_only:
        display = f"Pull request AI review: {summary.level}"
        out["notes"].append(display + (f" (findings: {findings})" if findings is not None else ""))
    if review_only:
        # a review: it only adds records to the review folder, so it has no lines to declare. What it
        # attests is in its attestation files, which lint checks with the others
        out["review"] = True
        problems += [f"the pull request description: {p}" for p in pr.unnamed]
        if folder.added:
            out["notes"].append(f"this change only adds files to the review folder ({project.config.review_dir}/)"
                                + (" and deletes record files there that cover no line" if folder.deleted else "")
                                + ": it is a review, so its description needs no declaration; its record files "
                                "record what it reviewed")
        elif folder.deleted:
            out["notes"].append(f"this change only deletes record files of the review folder "
                                f"({project.config.review_dir}/) that cover no line (aisignoff gc): it changes no "
                                "level, so its description needs no declaration")
    else:
        problems += [f"the pull request description: {p}" for p in pr.problems]
    from .gate import load as load_gate
    if not split and rules is not None and rules.config is not None and rules.config.history.enabled and against:
        # the base branch's gate rules are loaded for every pull request into it, whatever the change does (it may add
        # only a report, or turn [history] off): rules that can't be used stop every check alike (exit code 2, 0.46.0)
        if project.history is not None:
            project.history.gate_rules()
        else:
            load_gate(project.root, against)
    gate_rules = None
    if not review_only:
        # one source per run: the rules the lines were judged with, where the history read them
        gate_rules = (None if not dynamic else project.history.gate_rules() if project.history is not None
                      else load_gate(project.root, "HEAD" if split else against))
        problems += [f"the pull request description: {p}"
                     for p in description_problems(pr.pieces, gate_rules, _lands_lines(project, base))
                     if p not in problems]
        if gate_rules is not None:
            problems += [p for p in _gate_file_problems(project, gate_rules, declaration, base)
                         if p not in problems]
        if dynamic:
            problems += [p for p in _gate_annotation_problems(project, gate_rules, base) if p not in problems]
    if not review_only and rules is not None:
        problems += [p for p in _removed_entry_problems(project, rules.config, conservative=split) if p not in problems]
    if not split and rules is not None and rules.config is not None:
        what = (f"removes {FILENAME}" if project.config.path is None
                else f"alters {', '.join(rules.changed)} in {FILENAME}" if rules.changed else None)
        if rules.ignore_revs and project.config.path is not None:
            # its entries give lines back to the commits before them, as [history] steers resolution
            ignore = f"edits the entries of {rules.ignore_revs}"
            what = f"{what} and {ignore}" if what else ignore
        if rules.gate:
            # the gate's rules have one state, the default branch's: a change of them is committed there directly
            from .gate import FILE as GATE_FILE
            gate = f"{rules.gate} {GATE_FILE}"
            what = f"{what} and {gate}" if what else gate
        if what and getattr(args, "allow_protected_change", False):
            # allowed, but said out loud, and it doesn't lower the bar for this pull request itself
            out["notes"].append(f"the change {what} (allowed by --allow-protected-change)")
            if rules.gate and pr.proposed_gate_problems is None:
                pr.proposed_gate_problems = _gate_change_problems(project, rules.gate_text)
        elif what:
            problems.append(f"the change {what}, which only the branch it goes into "
                            f"{'can do' if project.config.path is None else 'sets'}: commit it there directly, "
                            "or let the check pass it with --allow-protected-change")
    problems += [p for p in pr.proposed_gate_problems or () if p not in problems]
    out["problems"] = problems
    return out




def _gate_change_problems(project: Project, text: str | None) -> list[str]:
    """On history adoption or a permitted gate edit, the gate file a change leaves (TEXT, None without a file)
    must be usable with the organisation's default as read now: valid, with a catch-all rule of each kind
    together, and a default it requires (inherit = "required") must be found. Else it would stop the check of every
    pull request after it (exit code 2), so it fails this one (exit code 1). A default of the organisation that can't
    be reached or understood stops this check too (GateError)."""
    from .gate import FILE, DefaultMissing, DefaultUnreadable, GateError, rules
    try:
        rules(project.root, text)
    except DefaultMissing as e:
        # the change's file requires a default that isn't found: it is the change's file that can't be used (exit
        # code 1, 0.46.0); a default that can't be reached or understood is the host's state, which stops the check
        return [f"the change's {FILE} can't be used as the gate's rules ({e}): once landed, it would stop the check "
                "of every pull request"]
    except DefaultUnreadable:
        raise
    except GateError as e:
        what = (f"the change deletes {FILE}, and the organisation's default alone can't be used as the gate's rules"
                if text is None else f"the change's {FILE} can't be used as the gate's rules")
        return [f"{what} ({e}): once landed, it would stop the check of every pull request"]
    return []


def _dead_record_file(project: Project, base: str | None):
    """For the check before the merge: whether a record file of the review folder that the change
    deletes covers no line any more (as of the change), so that it may be deleted."""
    history = project.history
    if history is None or not base:
        return None
    from .history import _git_bytes, hash_width, read_stored_record
    from .review_history import folder_at
    folder = folder_at(project.root, base)

    def dead(path: str) -> bool:
        from .review_history import is_record
        if not is_record(path, folder):
            return False  # evidence in a subfolder, never read: add-only like every other file there
        data = _git_bytes(project.root, "show", f"{base}:./{path}")
        if data is None:
            return False
        try:
            # read as the loader reads it, from the bytes: what stops every command on the default branch may go
            attestations = read_stored_record(project.root, data, path, hash_width(project.root))
        except ConfigError:
            # a record file the default branch can't read (an invalid file that landed past the check) records
            # nothing, and stops every command there: deleting it is the one way to repair that
            return True
        return history.is_dead(attestations, path)
    return dead


def dead_records(project: Project) -> tuple[list, list[str]]:
    """The entries of SIGNOFF.toml that cover no line any more, and the record files of the review
    folder all of whose entries cover none. Only after every file was resolved."""
    if project.history is None:
        return [], []
    dead = project.history.dead_records()
    ids = {id(e) for e in dead}
    own = [e for e in dead if e.filename == FILENAME]
    files: dict[str, bool] = {}
    for e in project.config.review_attestations:
        files[e.filename] = files.get(e.filename, True) and id(e) in ids
    return own, sorted(f for f, all_dead in files.items() if all_dead)


def _describe_entry(e) -> str:
    if not hasattr(e, "blob"):
        return f"[[commits]] entry {e.index} ({e.commit[:7]})"
    what = " ".join(x for x in (e.path, e.commit[:7] if e.commit else None) if x)
    return f"[[attestations]] entry {e.index} ({what})"


def _pull_request_json(pr) -> dict:
    return {"applies": pr["applies"], **pr["declaration"].as_dict(),
            "AI-Review-Findings": pr["findings"], "errors": pr["problems"]}


def _description_only(project: Project, args) -> int:
    """lint --declare-from in a repository without SIGNOFF.toml: no [history], so nothing reads the description from
    git and no gate applies: only that it is complete under the hard rules."""
    if args.base:
        from .diff import DiffError, merge_base
        try:
            _pr(args).merge_base = args.base if _pr(args).binding else merge_base(project.root, args.base)
        except DiffError as e:
            raise UsageError(str(e))
        _load_base_rules(project, args)
    pr = _pull_request(project, args)
    if getattr(args, "split", False):
        args.candidate_report = {"pull_request": _pull_request_json(pr), "problems": [], "files": []}
    for problem in pr["problems"]:
        print(f"✗ {printable(problem)}")
    for note in pr["notes"]:
        print(f"! {printable(note)}")
    print()
    if pr["problems"]:
        print(f"See {SPEC_URL}")
        return 1
    print(f"The pull request's declaration is complete (no {FILENAME}: only the description is checked). ✓")
    return 0


@dataclasses.dataclass(frozen=True)
class _Proposal:
    root: Path
    base: str
    head: str
    topic: str
    branch: str
    host: str
    extra_paths: tuple[str, ...]
    remote_url: str | None


@contextlib.contextmanager
def _isolated_proposal(proposal: _Proposal):
    """Evaluate pinned objects in a private checkout, never a concurrently changing HEAD."""
    from .history import _git, git_env
    top = Path(_git(proposal.root, "rev-parse", "--show-toplevel").rstrip("\n"))
    relative_root = proposal.root.relative_to(top)
    with tempfile.TemporaryDirectory(prefix="aisignoff-proposal-") as temp:
        clone = Path(temp) / "repo"
        env = git_env()
        def git(*args):
            run = subprocess.run(["git", *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if run.returncode:
                raise UsageError("cannot create an isolated checkout of the pinned proposal")
        git("clone", "--shared", "--no-checkout", "--quiet", str(top), str(clone))
        git("-C", str(clone), "update-ref", f"refs/heads/{proposal.branch}", proposal.base)
        git("-C", str(clone), "update-ref", f"refs/remotes/origin/{proposal.branch}", proposal.base)
        git("-C", str(clone), "symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{proposal.branch}")
        if proposal.remote_url:
            git("-C", str(clone), "remote", "set-url", "origin", proposal.remote_url)
        git("-C", str(clone), "checkout", "--quiet", "--detach", proposal.head)
        yield dataclasses.replace(proposal, root=clone / relative_root)


def _validate_protection_inputs(host: str, paths) -> tuple[str, ...]:
    """Validate settings used only by the independent protection check."""
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", host):
        raise UsageError("GIT_HOST must be a non-empty lowercase host slug (e.g. github, forgejo or gitea)")
    extra = []
    for path in paths or ():
        parts = path.split("/")
        if not path or path.startswith("/") or "\\" in path or any(p in ("", ".", "..") for p in parts):
            raise UsageError("--protect-path must name a nonempty repository-relative literal path")
        extra.append(path)
    return tuple(extra)


def _protection_inputs(args, *, validate: bool = True):
    """Read the local comparison inputs shared by protect and check-pr."""
    from .history import _commit
    root = Path(os.path.abspath(args.root))
    if any(path.is_symlink() for path in (root, *root.parents)):
        raise UsageError("the project root must not be a symbolic link or inside one")
    host = os.environ.get("GIT_HOST", "github")
    paths = getattr(args, "protect_path", None) or ()
    extra = _validate_protection_inputs(host, paths) if validate else tuple(paths)
    base, head = _commit(root, args.base), _commit(root, "HEAD")
    if not base or not head:
        raise UsageError("can't read the supplied base or HEAD: fetch both commits")
    return root, host, tuple(extra), base, head


def _prepare_proposal(args) -> _Proposal:
    """Pin a comparison before either verdict. The caller must fetch trusted host refs."""
    from . import prbody
    from .history import _commit, _git, default_branch_names, default_tip, is_ambiguous, is_merge_preview
    from .pullrequest import proposal_problem
    root, host, extra, base, head = _protection_inputs(args, validate=False)
    if os.environ.get("GITHUB_REF", "").startswith("refs/heads/gh-readonly-queue/"):
        raise UsageError("check-pr does not support merge queue context; check the pull request instead")
    if base == head:
        raise UsageError("the target and candidate are the same commit: provide an independently fetched target")
    # A result names one comparison, so git's preference (a tag before a branch) never decides which.
    for option, rev in (("--base", args.base), ("--topic", args.topic), ("--preview-topic", args.preview_topic)):
        if rev is not None and is_ambiguous(root, rev):
            raise UsageError(f"{option} {rev} is ambiguous: git finds several objects of this name. Give the full hash "
                             f"or a qualified name (refs/heads/{rev} for the branch)")
    requested_branch = getattr(args, "landing_branch", None)
    if requested_branch and requested_branch.startswith("refs/heads/"):
        requested_branch = requested_branch.removeprefix("refs/heads/")
    elif requested_branch and _git(root, "rev-parse", "--verify", "--quiet", f"refs/tags/{requested_branch}",
                                   check=False):
        raise UsageError(f"--landing-branch {requested_branch} is ambiguous: a tag has this name too. Give "
                         f"refs/heads/{requested_branch}")
    names = default_branch_names(root, None)
    branch = requested_branch or (names[0] if names else "")
    if requested_branch:
        if _git(root, "check-ref-format", "--branch", requested_branch, check=False) is None:
            raise UsageError("--landing-branch must name a valid branch")
        target = (_commit(root, f"refs/remotes/origin/{branch}") or
                  _commit(root, f"refs/heads/{branch}"))
    else:
        target = default_tip(root, None)
    named_base = (_git(root, "rev-parse", "--symbolic-full-name", args.base, check=False) or "").strip()
    for prefix in ("refs/heads/", "refs/remotes/origin/"):
        if named_base.startswith(prefix) and named_base[len(prefix):] != branch:
            raise UsageError("--base names a different branch than the independently selected landing branch")
    if args.preview_topic and target == head:
        remote = _commit(root, f"refs/remotes/origin/{branch}")
        if remote and remote == base:
            target = remote
    if target is None:
        raise UsageError("cannot determine the independently selected default branch tip")
    # HEAD never stands in for the topic: a checkout of something else would be judged as the proposal.
    topic = _commit(root, args.topic)
    if topic is None:
        raise UsageError(f"can't read --topic {args.topic} as a commit: fetch the topic")
    if topic == head and is_merge_preview(head):
        # the preview contains the target whether or not the topic does, so it can't show that the topic is synced
        raise UsageError("--topic is the merge preview that GitHub made for this pull request, not the tip of its "
                         "branch: fetch the tip (github.event.pull_request.head.sha) and pass it as --topic and as "
                         "--preview-topic")
    if args.preview_topic is not None and _commit(root, args.preview_topic) != topic:
        raise UsageError(f"--preview-topic {args.preview_topic} is not the commit of --topic {args.topic}")
    if args.preview_topic is None and head != topic:
        raise UsageError("HEAD is not the commit of --topic: check out the topic, or for a merge preview of it also "
                         "pass --preview-topic with the same commit")
    if _git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise UsageError("the split check needs full history: fetch it before checking")
    names = _git(root, "remote").split()
    selected = "origin" if "origin" in names else names[0] if names else None
    remote_url = _git(root, "remote", "get-url", selected).strip() if selected else None
    try:
        prbody.repository_of(remote_url or "")
    except prbody.BadRemote as e:
        raise UsageError(str(e)) from e
    # Refusals of a readable proposal come last: a missing input (2) must not look like a needed sync (1).
    if base != target:
        if _git(root, "merge-base", target, base, check=False) == base + "\n":
            raise ProposalRefusal("the target moved: fetch the target and take it into the topic")
        raise UsageError("--base is not the independently selected default branch tip; fetch the target again")
    if _git(root, "status", "--porcelain", "--untracked-files=no", "--ignore-submodules=dirty"):
        raise ProposalRefusal("the split check needs a clean checkout of committed inputs")
    problem = proposal_problem(root, base, head, topic if args.preview_topic is not None else None)
    if problem:
        raise ProposalRefusal(problem)
    return _Proposal(root, base, head, topic, branch, host, tuple(extra), remote_url)


def cmd_protect(args) -> int:
    """Compare committed inputs without relying on candidate exclusions or policy."""
    from .history import _commit
    from .pullrequest import proposal_problem
    root, host, extra, base, head = _protection_inputs(args)
    if args.preview_topic is not None:
        topic = _commit(root, args.preview_topic)
        if topic is None:
            raise UsageError("can't read the supplied preview topic")
        problem = proposal_problem(root, base, head, topic)
        if problem:
            raise ProposalRefusal(problem)
    print(f"Host protection paths: .{host}/")
    code, changes, applicable, incomplete = _protected_changes(root, base, head, host=host, extra_paths=extra)
    for change in changes:
        print(f"✗ protected change: {printable(change)}")
    if incomplete:
        print("The candidate configuration is unreadable, so its additional protected paths are unknown.")
    if not changes:
        print("No protected changes. ✓" if applicable else "Protection is not applicable in static mode.")
    return code


def _host_protection_paths(host: str, extra_paths: tuple[str, ...]) -> set[str]:
    folder = "." + host
    paths = {folder + "/workflows", folder + "/actions", folder + "/CODEOWNERS", *extra_paths}
    if host in ("forgejo", "gitea"):
        paths.update({".github/workflows", ".github/actions"})
    if host == "github":
        paths.update({".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"})
    return paths


def _comparison_identity(proposal: _Proposal) -> dict:
    """Public identifiers for the committed inputs; never include credentials or policy bytes."""
    from . import prbody
    from .config import committed_config
    from .history import _git
    top = Path(_git(proposal.root, "rev-parse", "--show-toplevel").rstrip("\n"))
    relative = proposal.root.relative_to(top).as_posix()
    project_paths = {FILENAME, ".github/aisignoff-gate.toml", ".git-blame-ignore-revs"}
    modes = []
    for rev in (proposal.base, proposal.head):
        try:
            config = committed_config(proposal.root, rev)
        except ConfigError:
            modes.append("unreadable")
            continue
        modes.append("absent" if config is None else "history" if config.history.enabled else "static")
        if config and config.history.ignore_revs_file:
            project_paths.add("/".join(p for p in config.history.ignore_revs_file.split("/") if p not in ("", ".")))
    watched = {str((proposal.root / path).relative_to(top)) for path in project_paths}
    watched.update(_host_protection_paths(proposal.host, proposal.extra_paths))
    remote = prbody.identity_of(proposal.remote_url) if proposal.remote_url else None
    return {"repository": list(remote) if remote else None, "project_root": relative,
            "object_format": _git(top, "rev-parse", "--show-object-format").strip(),
            "base_tree": _git(top, "rev-parse", proposal.base + "^{tree}").strip(),
            "candidate_tree": _git(top, "rev-parse", proposal.head + "^{tree}").strip(),
            "topic_tree": _git(top, "rev-parse", proposal.topic + "^{tree}").strip(),
            "target_mode": modes[0], "candidate_mode": modes[1], "watched_paths": sorted(watched),
            "aisignoff": __version__}


def _raw_protection_details(proposal: _Proposal) -> dict:
    """Explain known committed differences independently of protection applicability."""
    from .config import committed_config
    from .gate import FILE as GATE_FILE, GateError, committed_file, parse
    from .history import _git, HistoryError
    from .pullrequest import _entry_at
    top = Path(_git(proposal.root, "rev-parse", "--show-toplevel").rstrip("\n"))
    prefix = proposal.root.relative_to(top)
    def relative(path):
        return (prefix / path).as_posix()
    watched = {relative(FILENAME): "configuration", relative(GATE_FILE): "gate",
               relative(".git-blame-ignore-revs"): "ignore revisions"}
    watched.update({path: "host protection" for path in _host_protection_paths(proposal.host, ())})
    watched.update({path: "trusted extra path" for path in proposal.extra_paths})
    configs = []
    complete = True
    for rev in (proposal.base, proposal.head):
        try:
            config = committed_config(proposal.root, rev)
        except ConfigError:
            config = None
            complete = False
        configs.append(config)
        if config and config.history.ignore_revs_file:
            path = "/".join(p for p in config.history.ignore_revs_file.split("/") if p not in ("", "."))
            watched[relative(path)] = "ignore revisions"
    names = _git(top, "diff", "--name-only", "-z", "--no-renames", proposal.base, proposal.head, "--").split("\0")
    entries = []
    for name in sorted(set(names) - {""}):
        matches = [(path, reason) for path, reason in watched.items()
                   if name == path or name.startswith(path + "/") or path.startswith(name + "/")]
        if not matches:
            continue
        before, after = _entry_at(top, proposal.base, name), _entry_at(top, proposal.head, name)
        if before == after:
            continue
        if before is None:
            operation = "added"
        elif after is None:
            operation = "deleted"
        elif before[0][:2] != after[0][:2]:
            operation = "type changed"
        elif before[0] != after[0]:
            operation = "mode changed"
        else:
            operation = "content changed"
        reasons = sorted({"ancestor of " + reason if path.startswith(name + "/") else reason
                          for path, reason in matches})
        entries.append({"path": name, "before": before, "after": after,
                        "operation": operation, "reasons": reasons})
    notes = []
    if all(config is not None for config in configs):
        before, after = (config.history.ai_reviews_since for config in configs)
        if before != after:
            notes.append("Changing ai-reviews-since changes which AI reviews and findings count; a cutoff excludes records at or before it.")
    if any(entry["path"] == relative(GATE_FILE) for entry in entries):
        try:
            old, new = (committed_file(proposal.root, rev) for rev in (proposal.base, proposal.head))
            if old is not None and new is None:
                notes.append("Deleting the repository gate exposes the inherited organisation default when inheritance applies.")
            elif old is not None and new is not None and parse(old, GATE_FILE)[1] != parse(new, GATE_FILE)[1]:
                notes.append("Changing inheritance can change which organisation gate rules apply.")
        except (GateError, HistoryError):
            pass  # The raw change still identifies an invalid or unreadable gate.
    return {"complete": complete, "entries": entries, "notes": notes}


def _protected_changes(root: Path, base: str, head: str, *, host: str,
                       extra_paths: tuple[str, ...] = ()) -> tuple[int, list[str], bool, bool]:
    """Compare literal committed protected inputs, independently of the candidate's filters."""
    from .config import committed_config
    from .gate import FILE as GATE_FILE
    from .history import _git
    from .pullrequest import _entry_at

    top = Path(_git(root, "rev-parse", "--show-toplevel").rstrip("\n"))
    before_entry, after_entry = _entry_at(root, base, FILENAME), _entry_at(root, head, FILENAME)
    try:
        before = committed_config(root, base)
    except ConfigError as e:
        raise UsageError(f"cannot compare protected settings: target configuration is unreadable: {e}") from e
    incomplete = False
    try:
        after = committed_config(root, head)
    except ConfigError as e:
        if before_entry != after_entry and before is not None and before.history.enabled:
            after = None
            incomplete = True
        else:
            raise UsageError(f"cannot determine whether protection applies: candidate configuration is unreadable: {e}") from e
    if not ((before and before.history.enabled) or (after and after.history.enabled)):
        return 0, [], False, False
    project_paths = {FILENAME, GATE_FILE, ".git-blame-ignore-revs"}
    host_paths = _host_protection_paths(host, extra_paths)
    for cfg in (before, after):
        if cfg and cfg.history.ignore_revs_file:
            project_paths.add("/".join(part for part in cfg.history.ignore_revs_file.split("/") if part not in ("", ".")))
    def obstruction(where, rev, path):
        parts = path.split("/")
        for n in range(1, len(parts)):
            parent = "/".join(parts[:n])
            entry = _entry_at(where, rev, parent)
            if entry is not None and entry[0] != "040000":
                return parent, entry
        return None
    watched = [(root, path) for path in project_paths] + [(top, path) for path in host_paths]
    changes = set()
    for where, path in watched:
        if _entry_at(where, base, path) != _entry_at(where, head, path):
            changes.add(str((where / path).relative_to(top)))
        prior, current = obstruction(where, base, path), obstruction(where, head, path)
        if prior != current:
            for entry in (prior, current):
                if entry is not None:
                    changes.add(str((where / entry[0]).relative_to(top)))
    changes = sorted(changes)
    return (1 if changes else 0), changes, True, incomplete


def cmd_check_pr(args) -> int:
    """Evaluate candidate and protection against one pinned, committed proposal."""
    import hashlib
    from .history import _commit, HistoryError
    from .gate import GateError
    from .diff import DiffError
    handled = (UsageError, ConfigError, ProjectError, HistoryError, DiffError, GateError, OSError)

    def verdict(status, message):
        return {"status": status, "output": message}

    def emit(result):
        print(json.dumps(result, ensure_ascii=True))
        return result["candidate"]["status"]

    try:
        if not args.base or args.declare_from is None or args.landed:
            raise UsageError("check-pr needs --base and --declare-from and cannot use --landed")
        if args.topic is None:
            raise UsageError("check-pr needs --topic: the tip of the pull request's branch, fetched independently of "
                             "the checkout (git rev-parse TOPIC for a local branch)")
        if os.environ.get("GITHUB_ACTIONS", "").lower() == "true" and not args.author:
            raise UsageError("a hosted check-pr needs the independently supplied pull request author")
        if args.pr_number is not None and args.pr_number < 1:
            raise UsageError("--pr-number must be a positive pull request number")
        # Read the exact bytes once, including stdin. A description that can't be read is reported after the
        # comparison where there is one, and instead of a refusal of the proposal.
        description, unread = b"", None
        try:
            description = (sys.stdin.buffer.read() if args.declare_from == "-" else Path(args.declare_from).read_bytes())
            description.decode("utf-8")
        except (OSError, UnicodeDecodeError) as e:
            unread = UsageError(f"cannot read {args.declare_from}: {e}")
        try:
            proposal = _prepare_proposal(args)
        except ProposalRefusal as e:
            if unread is not None:
                raise unread from e
            return emit({"candidate": verdict(EXIT_PROBLEMS, str(e)), "protection": verdict(EXIT_USAGE, str(e))})
    except handled as e:
        bad = verdict(EXIT_USAGE, str(e))
        return emit({"candidate": bad, "protection": bad})

    digest = None
    policies = []
    identity = None
    diagnostics = None
    from . import gate, prbody
    gate_snapshot = {"where": prbody.owner_of(proposal.remote_url) if proposal.remote_url else None}
    gate_token = gate._snapshot_cache.set(gate_snapshot)
    try:
        with _isolated_proposal(proposal) as snapshot, tempfile.TemporaryDirectory(prefix="aisignoff-description-") as temp:
            protection_error = None
            try:
                _validate_protection_inputs(snapshot.host, snapshot.extra_paths)
            except handled as e:
                protection_error = str(e)
            if protection_error is None:
                try:
                    diagnostics = _raw_protection_details(snapshot)
                except handled as e:
                    diagnostics = {"complete": False, "entries": [], "notes": [], "error": str(e)}
            else:
                diagnostics = {"complete": False, "entries": [], "notes": [], "error": protection_error}
            identity_input = snapshot if protection_error is None else dataclasses.replace(snapshot, host="github", extra_paths=())
            identity = _comparison_identity(identity_input)
            if protection_error is not None:
                identity["watched_paths"] = []
            identity["pr_number"] = args.pr_number
            if unread is not None and not description:
                raise unread  # no file; one that isn't UTF-8 text fails Candidate alone, below
            digest = hashlib.sha256(description).hexdigest()
            path = Path(temp) / "description"
            path.write_bytes(description)
            candidate = copy.copy(args)
            candidate.root, candidate.base, candidate.split, candidate.pr = str(snapshot.root), snapshot.base, True, None
            candidate.proposal, candidate.declare_from = snapshot, str(path)
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                try:
                    status = cmd_lint(candidate)
                except handled as e:
                    print(str(e))
                    status = EXIT_USAGE
            candidate_result = verdict(status, output.getvalue())
            if hasattr(candidate, "candidate_report"):
                candidate_result["report"] = candidate.candidate_report
            try:
                if protection_error is not None:
                    raise UsageError(protection_error)
                status, changes, applicable, incomplete = _protected_changes(snapshot.root, snapshot.base, snapshot.head,
                                                                            host=snapshot.host, extra_paths=snapshot.extra_paths)
                protection_result = verdict(status, "\n".join(changes))
                protection_result.update({"applicable": applicable, "changes": changes, "incomplete": incomplete})
                from .pullrequest import _entry_at
                from .history import _git
                top = Path(_git(snapshot.root, "rev-parse", "--show-toplevel").rstrip("\n"))
                details = []
                for name in changes:
                    before, after = _entry_at(top, snapshot.base, name), _entry_at(top, snapshot.head, name)
                    details.append({"path": name, "before": before, "after": after})
                protection_result["entries"] = details
                if incomplete:
                    candidate_result = verdict(EXIT_USAGE, "the candidate configuration could not be fully compared")
                elif "unreadable" in (identity["target_mode"], identity["candidate_mode"]):
                    candidate_result = verdict(EXIT_USAGE, "a configuration read failed while identifying the comparison")
                    raise UsageError("a configuration read failed while identifying the comparison")
            except handled as e:
                protection_result = verdict(EXIT_USAGE, str(e))
        policies = [{"host": host, "owner": owner, "repository": owner + "/.github",
                     "path": gate.ORG_FILE,
                     "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest() if text is not None else None}
                    for (host, owner), text in sorted(gate_snapshot.get("policies", {}).items())]
    except handled as e:
        candidate_result = verdict(EXIT_USAGE, str(e))
        protection_result = verdict(EXIT_USAGE, str(e))
    finally:
        gate._snapshot_cache.reset(gate_token)
    if diagnostics is not None:
        protection_result["observed"] = diagnostics
    try:
        after = _prepare_proposal(args)
    except handled:
        after = None
    if after != proposal:
        bad = verdict(EXIT_USAGE, "the target or candidate moved during evaluation; fetch and rerun both checks")
        return emit({"candidate": bad, "protection": bad})
    return emit({"candidate": candidate_result, "protection": protection_result, "base": proposal.base,
                 "candidate_commit": proposal.head, "topic": proposal.topic, "landing_branch": proposal.branch,
                 "author": args.author, "git_host": proposal.host, "protected_paths": proposal.extra_paths,
                 "description_sha256": digest, "inherited_policies": policies, "comparison": identity})



def cmd_lint(args) -> int:
    if getattr(args, "allow_protected_change", False) and not args.base:
        raise UsageError("--allow-protected-change needs --base")
    project, binding_problems = _prepare_binding(args)
    if binding_problems:
        for problem in binding_problems:
            print(f"✗ {printable(problem)}")
        return EXIT_PROBLEMS
    if project is None:
        project = _open(args.root, committed=args.declare_from is not None)
    _default_base(project, args)
    if args.declare_from is not None and project.config.path is None:
        return _description_only(project, args)
    results = _history_results(project, args, quiet=True)  # its warnings are shown below, with the others
    pr = _pull_request(project, args)
    if getattr(args, "split", False):
        args.candidate_report = {"pull_request": _pull_request_json(pr) if pr is not None else None,
                                 "problems": _repository_problems(project, results),
                                 "files": [_result_json(r) for r in results]}
    if not results:
        print(f"✗ no files found below {project.root}")
    pr_problems, pr_notes = (pr["problems"], pr["notes"]) if pr else ([], [])
    files = [r.path for r in results]
    unused = project.unused_annotations(files)

    for problem in pr_problems:
        print(f"✗ {printable(problem)}")
    for problem in project.history_problems:
        print(f"✗ {printable(problem)}")
    _print_errors(results, args.max_files)
    for index in unused:
        print(f"{'✗' if args.strict else '!'} {project.config.path.name} annotation [{index}] matches no file")
    for warning in project.history_warnings:
        print(f"{'✗' if args.strict else '!'} {printable(warning)}")

    static = []
    folder = project.root / fs_name(project.config.review_dir) if project.config.review_dir else None
    if not project.config.history.enabled and folder is not None and folder.is_dir() \
            and any(f.is_file() for f in folder.glob("*.toml")):
        static.append(f"the record files of the review folder ({project.config.review_dir}/) count only with "
                      "[history]: without it, the declarations are static, and a file's AI review is its annotation's")
    for note in project.config.notes + project.history_notes + pr_notes + static:
        print(f"! {printable(note)}")
    waiting = _waiting(results)
    if waiting:
        print(f"! {waiting}")
    own, files = dead_records(project)
    if own or files:
        listed = [f"{FILENAME} {_describe_entry(e)}" for e in own] + files
        more = f" and {len(listed) - 3} more" if len(listed) > 3 else ""
        print(f"! {len(listed)} record(s) cover no line any more: {', '.join(listed[:3])}{more}. They change no "
              "level; 'aisignoff gc' deletes them (git history keeps them)")

    bad = sum(1 for r in results if r.errors)
    print()
    print(f"{len(results) - bad} of {len(results)} files have a valid declaration.")
    if project.history_used:
        lines = sum(p.lines for r in results for p in r.parts or ())
        bad_lines = sum(p.lines for r in results for p in r.parts or () if p.errors and not p.advisory)
        print(f"{lines - bad_lines} of {lines} lines have a valid declaration (line by line, from git history).")
    failed = not results or bad > 0 or bool(project.history_problems) or bool(pr_problems) or (args.strict and (unused or project.history_warnings))
    if failed:
        print(f"See {SPEC_URL}")
    else:
        print("All files are declared. ✓")
    return 1 if failed else 0


# ---------------------------------------------------------------- report
def cmd_report(args) -> int:
    if args.markdown and not args.tree:
        raise UsageError("--markdown needs --tree")
    if args.depth is not None and not args.tree:
        raise UsageError("--depth needs --tree")
    if args.depth is not None and args.depth < 0:
        raise UsageError("--depth must be 0 or more")
    if args.weight and not args.tree:
        raise UsageError("--weight needs --tree")
    if args.html and args.json and not args.tree:
        raise UsageError("--html writes no JSON: add --tree to print the tree as JSON as well")
    if args.title is not None and not args.html:
        raise UsageError("--title needs --html: it is the title of the HTML report")
    if args.files and args.json and not args.tree:
        raise UsageError("report --json lists every file already: --files goes with --tree there")
    args.weight = args.weight or "files"
    if args.tree and args.json and args.markdown:
        raise UsageError("give --json or --markdown, not both")
    project = _open(args.root, committed=args.declare_from is not None)
    _default_base(project, args)
    results = _history_results(project, args)
    if (args.with_source or args.since) and not args.html:
        raise UsageError("--with-source and --since need --html")
    if args.html or args.tree:
        from . import visualize
        tree = visualize.build_tree(project.root, results)
        if args.html:
            since = changes = None
            if args.since:
                from .diff import DiffError
                try:
                    sha, changes = visualize.changed_since(
                        project.root, args.since, [r.path for r in results],
                        project.history_used and project.config.history.ignore_whitespace)
                except DiffError as e:
                    raise UsageError(str(e))
                since = {"name": args.since, "commit": sha}
            html_tree = visualize.build_tree(project.root, results, source=args.with_source, changes=changes) \
                if (args.with_source or changes is not None) else tree
            meta = {**visualize.report_meta(project.root, title=args.title, since=since), "mode": _mode(project)}
            target = Path(args.html)
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                write_text(target, visualize.render_html(html_tree, meta))
            except OSError as e:
                raise UsageError(f"cannot write {target}: {e}")
            print(f"Wrote {args.html}", file=sys.stderr if args.tree else sys.stdout)
        if not args.tree:
            return 0
        if args.json:
            out = {**_json_header(), "mode": _mode(project), **tree,
                   "problems": _repository_problems(project, results)}
            pr = _pull_request(project, args)
            if pr is not None:  # as report --json: what the description declares, and what is wrong with it
                out["pull_request"] = {"applies": pr["applies"], **pr["declaration"].as_dict(),
                                       "AI-Review-Findings": pr["findings"], "errors": pr["problems"]}
            print(json.dumps(out, indent=2, ensure_ascii=False))
        elif args.markdown:
            print(visualize.render_markdown(tree, args.weight, args.depth, args.files))
            for note in [_waiting(results)] + ([STATIC_NOTE] if not project.history_used else []):
                if note:
                    print(f"\n_{note[0].upper() + note[1:]}._")
        else:
            print(visualize.render_text(tree, args.weight, args.depth, args.files))
            for note in [_waiting(results)] + ([STATIC_NOTE] if not project.history_used else []):
                if note:
                    print(f"\nnote: {note}")
        return 0
    if args.json:
        out = {**_json_header(), "mode": _mode(project), "files": [_result_json(r) for r in results],
               "problems": _repository_problems(project, results)}
        if project.history is not None:
            out["review_entries"] = project.history.review_entries()
        pr = _pull_request(project, args)
        if pr is not None:
            # the levels for labels and the like: what the description declares, and whether it applies
            out["pull_request"] = {"applies": pr["applies"], **pr["declaration"].as_dict(),
                                   "AI-Review-Findings": pr["findings"], "errors": pr["problems"]}
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    if args.files:
        width = max((len(r.path) for r in results), default=4)
        for r in results:
            status = "✓" if not r.errors else "✗"
            if r.parts is not None and len(r.parts) > 1:
                total = sum(p.lines for p in r.parts)
                shares = Counter()
                for p in r.parts:
                    shares[counted_short(p.declaration, p.errors)] += p.lines
                what = " · ".join(f"{k} {100 * n / total:.0f}%" for k, n in shares.most_common())
                line = f"{status} {printable(r.path):<{width}}  {what}"
            else:
                line = f"{status} {printable(r.path):<{width}}  {r.declaration.short()}  ({printable(r.declaration.source)})"
            if r.errors:
                line += "  " + "; ".join(printable(e) for e in r.errors)
            print(line)
        if not project.history_used:
            print(f"\nnote: {STATIC_NOTE}")
        return 0
    weight = "lines" if project.history_used else "files"
    units = defaultdict(float)
    for r in results:
        for _, _, w in weighted_parts(project.root, r, weight):
            units["all"] += w
    total = units["all"] or 1
    print(f"{len(results)} files" + (f", {int(total)} lines, declared line by line" if weight == "lines" else
                                      f"; {STATIC_NOTE}") + "\n")
    for key, _, title, levels, _, _ in AXIS_INFO:
        counts = Counter()
        for r in results:
            for d, errors, w in weighted_parts(project.root, r, weight):
                counts[counted_level(d, errors, key)] += w
        print(title)
        for level, name in list(levels.items()) + [("undeclared", "missing or invalid declaration")]:
            if counts[level]:
                print(f"  {level:<10} {name:<38} {counts[level]:>5g}  {100 * counts[level] / total:5.1f}%")
        print()
    counts = Counter()
    for r in results:
        for d, errors, w in weighted_parts(project.root, r, weight):
            counts[counted_findings(d, errors)] += w
    print("Findings (left open by the independent AI reviews)")
    for level, name in list(FINDINGS_LEVELS.items()) + [(UNREVIEWED, "No independent AI review since last change")]:
        if counts[level]:
            print(f"  {level:<10} {name:<46} {counts[level]:>5g}  {100 * counts[level] / total:5.1f}%")
    print()
    if _waiting(results):
        print(f"note: {_waiting(results)}")
    return 0


# Version of the --json output of report and diff. Raised only for changes that can break a
# reader (a key removed, renamed or with a new meaning); new keys may appear at any time.
JSON_FORMAT = 1


def _json_header() -> dict:
    return {"format": JSON_FORMAT, "aisignoff": __version__}


STATIC_NOTE = ("static declarations (no [history]): self-declared in SIGNOFF.toml, not checked against git history or "
               "by the gate")


def _mode(project: Project) -> str:
    """"history": the lines are worked out from git history, and the gate checks what a change declares; "static":
    the annotations of SIGNOFF.toml declare the files, as a person wrote them, checked by nothing else."""
    return "history" if project.history_used else "static"


def _result_json(r) -> dict:
    # Findings: the findings level (F0-F3, F- for no independent AI review), from AI-Review-Findings
    # with parts, the file-level keys are those of the part with the most lines, its findings level included
    # (from that part's errors, not those of the file's other parts)
    main = next((p for p in r.parts if p.declaration is r.declaration), None) if r.parts else None
    out = {"path": r.path, **r.declaration.as_dict(),
           FINDINGS_AXIS: counted_findings(r.declaration, main.errors if main is not None else r.errors),
           "errors": r.errors}
    if r.parts is not None:
        # kinds: where each axis comes from (commit, branch, attestation, file, declared; null: nowhere)
        out["parts"] = [{"lines": p.lines, "runs": p.runs, **p.declaration.as_dict(),
                         FINDINGS_AXIS: counted_findings(p.declaration, p.errors), "errors": p.errors,
                         "kinds": dict(zip((GEN, HUM, AIR), p.kinds)), "advisory": p.advisory}
                        for p in r.parts]
    return out


# ---------------------------------------------------------------- annotate
def _real(path: str) -> str:
    """Absolute path with symlinked directories resolved, but not the last component."""
    a = os.path.abspath(path)
    return os.path.join(os.path.realpath(os.path.dirname(a)), os.path.basename(a))


def _pattern(root: Path, arg: str) -> str:
    """Turn a command-line argument into a pattern relative to the project root.

    Existing files and directories are escaped so they match exactly (even with * or ?
    in their name); symlinks are not followed. Anything else is a glob, taken relative
    to the current directory like the shell would.
    """
    root_real = os.path.realpath(root)
    if os.path.lexists(arg):
        bare = arg.rstrip("/") or arg
        # where a symlink itself is: a symlink in the project is a file of its own, even one to the root
        place = os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(bare))), os.path.basename(bare))
        inside = os.path.islink(bare) and not os.path.relpath(place, root_real).startswith("..")
        if os.path.realpath(arg) == root_real and not inside:
            return "**"  # the project root itself, also when named through a symlink outside it
        full = _real(arg)
        rel = os.path.relpath(full, root_real)
        if rel == ".." or rel.startswith(".." + os.sep) or os.path.isabs(rel):
            raise UsageError(f"{arg} is outside the project root {root}")
        rel = git_name(Path(rel).as_posix())  # a name as git gives it, as SIGNOFF.toml holds it
        if os.path.isdir(full) and not os.path.islink(full):
            return "**" if rel == "." else escape(rel) + "/**"
        return escape(rel)
    if not any(c in arg for c in "*?"):
        raise UsageError(f"{arg} does not exist (quote glob patterns)")
    if os.path.isabs(arg) or ".." in Path(arg).parts:
        raise UsageError(f"glob {arg!r}: use a pattern relative to the current directory, without '..'")
    pattern = git_name(arg.removeprefix("./"))
    cwd_rel = git_name(os.path.relpath(os.path.realpath(os.getcwd()), root_real))
    if cwd_rel == ".." or cwd_rel.startswith(".." + os.sep):
        return pattern  # working outside the project: globs are relative to the root
    if cwd_rel != ".":
        pattern = escape(Path(cwd_rel).as_posix()) + "/" + pattern
    return pattern


def _append_annotation(root: Path, patterns: list[str], values: dict, precedence: str | None,
                       comments: list[str] = ()) -> Path:
    block = ["", *[f"# {c}" for c in comments], "[[annotations]]",
             f"path = {_toml_value(patterns[0] if len(patterns) == 1 else patterns)}"]
    if precedence:
        block.append(f'precedence = "{precedence}"')
    block += [f"{k} = {_toml_value(v)}" for k, v in values.items()]
    return _append_toml(root, block)


def _append_toml(root: Path, block: list[str]) -> Path:
    """Append lines to SIGNOFF.toml; restore it if the result is no longer valid."""
    try:
        target = config_path(root)
    except ConfigError as e:
        raise UsageError(str(e))
    # newline="": the file as it is, so that a file with CRLF line ends keeps them (and is restored byte for byte)
    old = _read_as_is(target) if target.exists() else None
    text = old if old is not None else f"version = {VERSION}\n"
    eol = "\r\n" if "\r\n" in text else "\n"
    if not text.endswith("\n"):
        text += eol
    write_text(target, text + eol.join(block) + eol)
    try:
        load(root)  # make sure the result is still a valid SIGNOFF.toml
    except ConfigError as e:
        if old is None:
            target.unlink()
        else:
            write_text(target, old)
        raise UsageError(f"{e}; {target.name} was left unchanged")
    return target


def _read_as_is(path: Path) -> str:
    """A text file with its line ends as they are (CRLF too)."""
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def _shown(root: Path, target: Path) -> str:
    try:
        return target.resolve().relative_to(root).as_posix()
    except ValueError:
        return str(target)


def _review_target(project: Project, name: str) -> Path:
    """The attestation file --to names: a new .toml file in the review folder."""
    folder = project.config.review_dir
    if not folder:
        raise UsageError('--to needs a review folder ([review] dir is "")')
    target = Path(name)
    if not target.is_absolute():
        target = Path.cwd() / target
    target = target.resolve()
    try:
        rel = git_name(target.relative_to(project.root).as_posix())
    except ValueError:
        raise UsageError(f"{name} is outside the project root {project.root}")
    if not project.config.is_record_file(rel):
        raise UsageError(f"--to names a .toml file directly in the review folder ({folder}/), such as "
                         f"{folder}/pull12.toml (files in its subfolders aren't read as records)")
    if target.exists():
        raise UsageError(f"{rel} exists: the review folder keeps every review as it was recorded, so write a new file")
    import subprocess
    try:
        from .history import git_env
        # without GIT_LITERAL_PATHSPECS, with which check-ignore doesn't apply the ignore rules' patterns
        env = {k: v for k, v in git_env().items() if k != "GIT_LITERAL_PATHSPECS"}
        ignored = subprocess.run(["git", "-C", str(project.root), "check-ignore", "-q", "--", fs_name(rel)],
                                 capture_output=True, env=env).returncode == 0
    except OSError:
        ignored = False
    if ignored:
        raise UsageError(f"git ignores {rel}, so it would never be read as a record (nor committed): choose another name, "
                         "or change .gitignore")
    return target


def _new_record_name(project: Project, what: str) -> Path:
    """A new record file in the review folder: <date>-<what>.toml, numbered if that exists."""
    import datetime
    import re
    stem = f"{datetime.date.today().isoformat()}-{re.sub(r'[^A-Za-z0-9._-]+', '-', what)[:40].strip('-') or 'record'}"
    folder = project.root / fs_name(project.config.review_dir)
    target, n = folder / f"{stem}.toml", 1
    while target.exists():
        n += 1
        target = folder / f"{stem}-{n}.toml"
    return target


def _write_review(root: Path, target: Path, block: list[str]) -> Path:
    """Write a new record file; remove it again if the result isn't a valid one."""
    target.parent.mkdir(parents=True, exist_ok=True)
    head = ["# An independent AI review, recorded by 'aisignoff attest'. The review folder keeps it as it is once it",
            "# has landed: a later review goes into a new file.", "version = 1"]
    # created, never replaced: a record of another review written meanwhile under the same name stays (two attest
    # runs at once); the file appears whole or not at all
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(("\n".join(head + block) + "\n").encode("utf-8"))
        os.chmod(tmp, 0o666 & ~_umask())
        try:
            os.link(tmp, target)
        except FileExistsError:
            raise UsageError(f"{target} exists (written meanwhile?): a record file is never overwritten, attest again")
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
    try:
        load(root)
    except ConfigError as e:
        target.unlink()
        raise UsageError(f"{e}; nothing was written")
    return target


def cmd_annotate(args) -> int:
    root = Path(args.root)
    if not root.is_dir():
        raise UsageError(f"project root {root} is not a directory")
    values = _values(args)
    dynamic = _dynamic(root)
    if not dynamic and AIR not in values:
        values[AIR] = "A0"  # static: an annotation declares all three levels; no AI review unless -a says one
    _check_complete(values, dynamic)

    patterns = [_pattern(root, a) for a in args.paths]
    if dynamic:  # without [history], no gate: the declarations are static
        # generation and human review only, as the check before the merge judges an annotation: its AI review is A0,
        # which min-ai doesn't ask of an annotation
        gate_problems = _gate_command_problems(root, Declaration.from_mapping({AIR: "A0", **values}, "command line"),
                                               patterns, axes={0, 1})
        if gate_problems:
            raise UsageError("the gate's rules refuse it: " + "; ".join(gate_problems))
    target = _append_annotation(root, patterns, values, args.precedence)
    print(f"Added an annotation for {', '.join(patterns)} to {target}")
    return 0


# ---------------------------------------------------------------- attest
def _git_out(root: Path, *args: str, strip: bool = True) -> str | None:
    import subprocess
    from .history import GIT, git_args, git_env
    try:
        # surrogateescape: a commit message or a file name in another encoding, as the history reads them
        r = subprocess.run([*GIT, "-C", str(root), *git_args(args)], env=git_env(), capture_output=True, text=True,
                           encoding="utf-8", errors="surrogateescape")
    except FileNotFoundError:
        raise UsageError("git is not installed")
    if r.returncode != 0:
        return None
    return r.stdout.strip() if strip else r.stdout


@dataclasses.dataclass
class _Entry:
    """The target of an [[attestations]] entry that attest is about to write."""

    commit: str | None  # "self" or a full hash
    path: str | None
    blob: str | None


def _self_files(project: Project) -> tuple[str, str, dict[str, str]]:
    """For attest --self: the merge base of HEAD with the default branch, and the files the change on this branch
    changes outside the review folder (they differ between that merge base and HEAD, and HEAD has them), each with its
    blob at HEAD (a symbolic link's: its target). A submodule is no file. Paths relative to the project root."""
    from .history import default_tip
    root = project.root
    tip = default_tip(root, project.config.history.default_branch)
    if not tip:
        raise UsageError("--self records the review of the change on this branch, and there is no default branch to "
                         "tell its files from ([history] default-branch)")
    head = _git_out(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    start = _git_out(root, "merge-base", head, tip) if head else None
    if not start:
        raise UsageError("--self records the review of the change on this branch: commit the change first")
    out = _git_out(root, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", "--relative", start, head, "--",
                   strip=False) or ""
    fields, files = out.split("\0"), {}
    for k in range(0, len(fields) - 1, 2):
        meta, path = fields[k], fields[k + 1]
        if not meta.startswith(":"):
            break
        _old_mode, mode, _old, blob, status = meta[1:].split()[:5]
        if status != "D" and mode != "160000" and not project.config.in_review_dir(git_name(path)):
            files[git_name(path)] = blob
    return start, head, files


def _self_folder_changed(project: Project, start: str, head: str) -> bool:
    from .review_history import folder_at, review_steps
    root = project.root
    return (folder_at(root, start) != project.config.review_dir
            or any(step.old != step.folder for step in review_steps(root, head, start)))


def _self_paths(project: Project, args, files: dict[str, str]) -> list[str]:
    """The files attest --self records: those of the change that the command names (a folder: those in it), else all."""
    root = project.root
    if not args.paths:
        return sorted(files)
    dirty = set(_uncommitted(project, None))
    new = {git_name(f) for f in (_git_out(root, "ls-files", "--others", "--exclude-standard", "-z", strip=False)
                                 or "").split("\0") if f}
    chosen: list[str] = []
    for arg in args.paths:
        if not os.path.lexists(arg):
            raise UsageError(f"{arg} does not exist")
        rel = os.path.relpath(_real(arg), str(root))
        if rel == ".." or rel.startswith(".." + os.sep) or os.path.isabs(rel):
            raise UsageError(f"{arg} is outside the project root {root}")
        rel = "" if rel == "." else git_name(Path(rel).as_posix())
        if os.path.isdir(arg) and not os.path.islink(arg):
            found = sorted(f for f in files if not rel or f.startswith(rel + "/"))
            if not found:
                raise UsageError(f"the change on this branch changes no file in {arg} (committed)")
        elif rel in files:
            found = [rel]
        elif rel in dirty or rel in new:
            raise UsageError(f"{rel} isn't committed as it is: a review names the content of a commit, so commit it "
                             "first")
        else:
            raise UsageError(f"the change on this branch doesn't change {rel}: a review of a change names the files "
                             "it changes")
        chosen += [f for f in found if f not in chosen]
    return chosen


def _uncommitted(project: Project, paths: list[str] | None) -> list[str]:
    """Those of PATHS (files HEAD has; None: all) that the work tree or the index has otherwise: each compared with
    HEAD on its own, since a file staged with other bytes and restored in the work tree differs in the index only."""
    dirty: list[str] = []
    for cached in ((), ("--cached",)):
        out = _git_out(project.root, "diff", *cached, "--name-only", "-z", "--no-renames", "--relative", "HEAD",
                       strip=False) or ""
        dirty += [git_name(f) for f in out.split("\0") if f and git_name(f) not in dirty]
    return dirty if paths is None else [p for p in paths if p in set(dirty)]


def _stale_entries(project: Project, start: str, blobs: dict[str, str], files: dict[str, str]) -> dict[str, list]:
    """The "self" entries of the record files the branch adds (the merge base START doesn't have them) that review
    nothing of this change any more: those that name a file of BLOBS (path -> its blob at HEAD, the files this call
    records) as another content, a state of the file that is gone, which the new record replaces; and those of a file
    that the change no longer has or no longer changes (not among FILES, the change's files), whatever this call
    records. By record file."""
    from .config import SELF
    out: dict[str, list] = {}
    added: dict[str, bool] = {}
    for a in project.config.review_attestations:
        if a.filename not in added:
            added[a.filename] = _git_out(project.root, "cat-file", "-e", f"{start}:./{a.filename}") is None
        if not (added[a.filename] and a.commit == SELF and a.path is not None):
            continue
        if a.path not in files or (a.path in blobs and a.blob != blobs[a.path]):
            out.setdefault(a.filename, []).append(a)
    return out


def _not_in_commit(sha: str, path: str, now: dict[str, set[str]], what: str) -> None:
    """A path that names no file of commit SHA as the commit had it: refused, with the name the commit had when it is
    the name now of one of its files (contract 5.3: one name, the commit's)."""
    was = [name for name, current in now.items() if path in current]
    if was:
        raise UsageError(f"{what} {path}, which {sha[:7]} had as {was[0]}: a file of a commit is named as the commit "
                         f"had it, so give {was[0]}")
    raise UsageError(f"{what} {path}, which is no file {sha[:7]} changed (a file of a commit is named as the commit "
                     "had it)")


def _commit_paths(project: Project, args, sha: str, files: set[str], history) -> tuple[list[str], dict[str, set[str]]]:
    """attest --commit: the files given (args.paths, files or folders), each by its name in commit SHA, and each file
    the commit changed maps to its current target names. Paths given to the command must name files the commit
    changed, in their commit-time spelling (contract 5.3)."""
    root = project.root
    now = {name: history.commit_targets(sha, name) for name in sorted(history.commit_names(sha))}
    chosen: list[str] = []
    for arg in args.paths:
        rel = os.path.relpath(os.path.abspath(arg), str(root))
        if rel == ".." or rel.startswith(".." + os.sep) or os.path.isabs(rel):
            raise UsageError(f"{arg} is outside the project root {root}")
        rel = "" if rel == "." else git_name(Path(rel).as_posix())
        found = [name for name in now if not rel or name == rel or name.startswith(rel + "/")]
        if not found:
            _not_in_commit(sha, rel, now, "the path given is")
        present = [name for name in found if now[name] & files]
        if not present:
            raise UsageError(f"{arg}: {sha[:7]} changed it, but there is no such file that needs a declaration now "
                             "(deleted since, or excluded)")
        chosen += [name for name in present if name not in chosen]
    return chosen, now


def _finding_map(args, values: dict) -> dict[str, str]:
    """The --finding SEVERITY=PATH options: path -> the severity of that file (the usage errors are here)."""
    given = getattr(args, "finding", None) or []
    if not given:
        return {}
    if values.get(AIR) not in FINDINGS_REVIEWS or HUM in values:
        raise UsageError("--finding sets the findings of a file in an independent AI review: give it with -a A1, A2 "
                         "or A3, without -H")
    per: dict[str, str] = {}
    for item in given:
        severity, eq, path = item.partition("=")
        severity = findings_value(severity)
        if not eq or not path:
            raise UsageError(f"--finding {item!r}: write SEVERITY=PATH, such as major=src/x.py")
        if severity not in (NO_FINDINGS, *SEVERITIES):
            raise UsageError(f"--finding {item!r}: {severity!r} is not a severity ({NO_FINDINGS}, "
                             f"{', '.join(SEVERITIES)})")
        if path in per:
            raise UsageError(f"--finding names {path} twice")
        per[path] = severity
    return per


def _entry_values(values: dict, per: dict[str, str], rel: str | None) -> dict:
    """The values of the entry for REL: the call's, with the findings of that file if --finding names it."""
    return {**values, FINDINGS: per[rel]} if rel in per else values


def _differing(values: dict, per: dict[str, str], recorded: list[str | None]) -> str:
    """The sentence that lists the recorded files whose findings differ from --findings (empty: none)."""
    shown = [f"{rel} ({per[rel]})" for rel in recorded if rel in per and per[rel] != values.get(FINDINGS)]
    return f" Findings other than {values[FINDINGS]}: {', '.join(shown)}." if shown else ""


def _unrecorded(per: dict[str, str], recorded: list[str], why: str) -> None:
    missing = [p for p in per if p not in recorded]
    if missing:
        raise UsageError(f"--finding names {_named_files(missing)}, which {why}")


def _named_files(paths: list[str]) -> str:
    return ", ".join(paths[:10]) + (f" and {len(paths) - 10} more" if len(paths) > 10 else "")


def _attest_self(project: Project, args, values: dict, target_file: Path, per: dict[str, str],
                 start: str, files: dict[str, str]) -> int:
    """attest --self: the AI review of the change on this branch, one entry per file it reviewed, each with the file's
    content at HEAD (blob), which the check before the merge compares with what the change lands. Entries of the
    branch's record files that name another content of a file it records now are removed: a state that is gone."""
    from .config import SELF, parse_record_file
    from .history import entry_identity
    root = project.root
    if not files:
        raise UsageError("the change on this branch changes no file outside the review folder since it left the "
                         "default branch: there is nothing to record")
    chosen = _self_paths(project, args, files)
    _unrecorded(per, chosen, "this call doesn't record: it is not a file of the change on this branch, or not among "
                "the files given")
    overridden = [rel for rel in chosen if (a := project.config.match(rel)) is not None and a.precedence == "override"]
    if overridden and args.paths:
        raise UsageError(f'{overridden[0]} is declared by an annotation with precedence = "override", which an '
                         "attestation can't raise; change the annotation instead (aisignoff annotate)")
    if overridden:
        # the override declares these files A0 as a whole: a record of them would review nothing that counts
        chosen = [rel for rel in chosen if rel not in overridden]
        _unrecorded(per, chosen, 'is declared by an annotation with precedence = "override", which an attestation '
                    "can't raise")
        if not chosen:
            raise UsageError(f"the change on this branch changes only files declared by an annotation with "
                             f'precedence = "override" ({_named_files(overridden)}), which an attestation can\'t '
                             "raise: there is nothing to record")
    dirty = _uncommitted(project, chosen)
    if dirty:
        raise UsageError(f"{_named_files(dirty)} isn't committed as it is: a review names the content of a commit, so "
                         "commit it first (or name the files to record)")
    gate_problems = _gate_command_problems(args.root, Declaration.from_mapping(values, "command line"), list(chosen),
                                           scope="review")
    if gate_problems:
        raise UsageError("the gate's rules refuse it: " + "; ".join(gate_problems))
    blobs = {rel: files[rel] for rel in chosen}
    stale = _stale_entries(project, start, blobs, files)
    rewrites: dict[str, str | None] = {}  # record file -> its text without the stale entries; None: delete it
    for name, entries in stale.items():
        before = [a for a in project.config.review_attestations if a.filename == name]
        if len(entries) == len(before):
            rewrites[name] = None
            continue
        try:
            text = remove_tables(_read_as_is(root / fs_name(name)), "attestations", {a.index for a in entries},
                                 len(before))
            # the tables are told apart by their lines, which a string over several lines can look like: exactly the
            # stale entries are gone, and the others read as they did, or nothing is written
            if [entry_identity(a) for a in parse_record_file(text, name)] != \
                    [entry_identity(a) for a in before if not any(a is e for e in entries)]:
                raise ConfigError("the entries left over aren't the ones expected")
            rewrites[name] = text
        except (OSError, ConfigError) as e:
            raise UsageError(f"{name} has entries that review nothing of this change any more ({entries[0].path}) "
                             f"and can't be removed ({e}); nothing was written: remove them by hand, then record again")
    block = []
    for rel in chosen:
        block += ["", "[[attestations]]", f'commit = "{SELF}"', f"path = {_toml_str(rel)}", f'blob = "{blobs[rel]}"']
        block += [f"{k} = {_toml_value(v)}" for k, v in _entry_values(values, per, rel).items()]
    target = _write_review(root, target_file, block)
    removed = []
    for name, text in rewrites.items():
        path = root / fs_name(name)
        if text is None:
            path.unlink()
            removed.append(f"{name} (deleted: it had no other entry)")
        else:
            write_text(path, text)
            removed.append(f"{name} entr{'y' if len(stale[name]) == 1 else 'ies'} "
                           f"{', '.join(str(a.index) for a in stale[name])}")
    n = len(chosen)
    print(f"Recorded the {values[AIR]} review of {n} file{'s' * (n != 1)} of this change in {_shown(root, target)}: "
          f"{_named_files(chosen)}.{_differing(values, per, chosen)}")
    if overridden:
        print(f"Left out {_named_files(overridden)}: declared by an annotation with precedence = \"override\", which "
              "an attestation can't raise (the gate's min-ai doesn't apply to such a file).")
    if removed:
        print("Removed the entries that review nothing of this change any more (an earlier state of a file, or a file "
              f"the change no longer has or changes): {'; '.join(removed)}.")
    print("Commit it with its report. A file it names that changes later needs a new review of it "
          "('aisignoff attest --self PATH'); a file of the change it doesn't name has no AI review (A0).")
    return 0


def cmd_attest(args) -> int:
    project = _open(args.root)
    root = project.root
    if _git_out(root, "rev-parse", "--is-inside-work-tree") != "true":
        raise UsageError("attestations need a git repository")
    if not project.config.history.enabled:
        raise UsageError(f"attestations need [history] in {FILENAME}: without it, the declarations are static, and a "
                         "file's review is declared by its annotation ('aisignoff annotate')")
    from .history import check_git
    check_git()  # it reads history: git's version is checked first, as wherever history is read
    values = _values(args)
    if GEN in values or ASSISTED in values:
        raise UsageError("an attestation records a review (-H, -a): the generation of a line is declared by "
                         "the commit that landed it, and corrected with a [[commits]] entry")
    given = [k for k in (HUM, AIR) if k in values]
    if not given:
        raise UsageError("give at least one review level to attest (-H or -a)")
    if values.get(AIR) == "A0":
        raise UsageError("A0 means no AI review, so there is nothing to attest: an attestation records a review "
                         "that was done, and only raises the levels of the lines it covers")
    if values.get(AIR) in FINDINGS_REVIEWS and FINDINGS not in values:
        raise UsageError(f"an AI review of {values[AIR]} records what it found: give --findings ({NO_FINDINGS}, "
                         f"{', '.join(SEVERITIES)}); it sets the findings level of the attested lines")
    per = _finding_map(args, values)
    if AIR in values:
        # the checks of the entry that the check before the merge makes: the review folder is add-only, so a record
        # lint fails on would have to be deleted by hand
        from .history import pieces_from_values
        from .pullrequest import review_problems
        piece = pieces_from_values(values, "command line", "attestation").get(2)
        found = review_problems(root, piece, values[FINDINGS])
        if found:
            raise UsageError("; ".join(found))
    problems = [e for e in validate(Declaration.from_mapping(values, "command line"), gate=True)
                if not any(e == f"missing {k}" for k in (GEN, HUM, AIR))]
    if problems:
        raise UsageError("incomplete declaration: " + "; ".join(problems))
    if args.at and args.commit:
        raise UsageError("give --at (whole files, as of a commit) or --commit (the lines a commit landed), not both")
    if args.self and (args.at or args.commit or HUM in values):
        raise UsageError("--self records the AI review of the change on this branch (-a), the lines of the commit that "
                         "lands it: it goes without --at, --commit and -H")
    if not args.paths and not args.commit and not args.self:
        raise UsageError("give the files to attest, --commit or --self")
    self_files = _self_files(project) if args.self else None
    if self_files is not None:
        start, head, files = self_files
        if _self_folder_changed(project, start, head):
            print("aisignoff attest: --self refuses a change that reconfigures [review] dir or moves the review "
                  "folder. Land that maintenance on its own, without --self.", file=sys.stderr)
            return EXIT_PROBLEMS
    target_file = None
    if AIR in values and HUM in values:
        raise UsageError(f"an AI review goes into a record file of the review folder, never into {FILENAME} (0.27.0): "
                         f"attest the person's review (-H) and the AI review (-a, with --to or a new record file) "
                         "in two calls")
    if HUM not in values and not args.to:
        # an AI review goes into a new file in the review folder, never SIGNOFF.toml
        if not project.config.review_dir:
            raise UsageError('an AI review is recorded in the review folder, and [review] dir is "", so this '
                             "repository has no place for one: set a review folder (a protected setting)")
        what = (_git_out(root, "rev-parse", "--short=7", "--verify", "--quiet", f"{args.commit}^{{commit}}") or args.commit
                if args.commit else (_git_out(root, "symbolic-ref", "--short", "-q", "HEAD") or "self")
                if args.self else Path(args.paths[0]).stem if args.paths else "review")
        args.to = str(_new_record_name(project, what))
    if args.to:
        target_file = _review_target(project, args.to)
        if HUM in values:
            raise UsageError(f"an attestation file in the review folder records an AI review: a person's review "
                             f"(-H) goes into {FILENAME}, without --to")
        if values.get(AIR) not in FINDINGS_REVIEWS:
            raise UsageError("an attestation file in the review folder records an independent AI review: give -a "
                             "A1, A2 or A3")
    if args.self:
        relative = git_name(target_file.relative_to(root).as_posix())
        if _git_out(root, "cat-file", "-e", f"{start}:./{relative}") is not None:
            raise UsageError(f"{relative} already exists at the start of this branch: choose a new record file")
        return _attest_self(project, args, values, target_file, per, start, files)
    history = project._history(None, None, quiet=True)
    sha = None
    if args.commit:
        sha = history._resolve(f"{args.commit}^{{commit}}")  # whatever git resolves, not a stored hash
        if not sha:
            raise UsageError(f"{args.commit} is not a commit")
        if sha not in history.order:
            raise UsageError(f"{args.commit} isn't a commit of the default branch's first-parent history (a commit inside a "
                             "merged branch?): an attestation of a commit covers the lines that commit landed on the "
                             "default branch, so name its merge or squash commit")
    files = set(project.files())
    chosen: list[str] = []
    now: dict[str, set[str]] = {}
    if sha:
        chosen, now = _commit_paths(project, args, sha, files, history)
    for arg in [] if sha else args.paths:
        if not os.path.lexists(arg):
            raise UsageError(f"{arg} does not exist")
        rel = os.path.relpath(_real(arg), str(root))
        if rel == ".." or rel.startswith(".." + os.sep) or os.path.isabs(rel):
            raise UsageError(f"{arg} is outside the project root {root}")
        rel = "" if rel == "." else git_name(Path(rel).as_posix())  # as git names it, as project.files() does
        if os.path.isdir(arg) and not os.path.islink(arg):
            found = sorted(f for f in files if not rel or f.startswith(rel + "/"))
            if not found:
                raise UsageError(f"{arg} contains no declared files")
            chosen += [f for f in found if f not in chosen]
        elif rel in files:
            if rel not in chosen:
                chosen.append(rel)
        else:
            raise UsageError(f"{arg} is not a file that needs a declaration (excluded or ignored?)")
    touched = [name for name, targets in now.items() if targets & files]
    if not sha:
        current = set(chosen)
    elif chosen or per:
        current = set().union(*(now[name] for name in (chosen or touched)))
    else:
        current = history.commit_targets(sha)
    if AIR in values:
        gate_problems = _gate_command_problems(args.root, Declaration.from_mapping(values, "command line"),
                                               sorted(current) or [None], scope="review")
        if gate_problems:
            raise UsageError("the gate's rules refuse it: " + "; ".join(gate_problems))
    for rel in sorted(current if not sha or chosen else ()):
        annotation = project.config.match(rel)
        if annotation is not None and annotation.precedence == "override":
            raise UsageError(f'{rel} is declared by an annotation with precedence = "override", which an '
                             "attestation can't raise; change the annotation instead (aisignoff annotate)")

    left_out: list[str] = []
    if sha and per:
        # a finding per file: one entry per file the commit changed against its first parent and that it has, by its
        # name in the commit; none without a path, which would
        # cover the same lines again
        left_out = [name for name in now if name not in touched]  # said, never left out silently
        for path in per:
            if path not in now:
                _not_in_commit(sha, path, now, "--finding names")
        _unrecorded(per, touched, f"{sha[:7]} changed, but there is no such file that needs a declaration now")
        if chosen:
            _unrecorded(per, chosen, "is not among the files given")
        entries = [_Entry(sha, rel, None) for rel in chosen or touched]
        if not entries:
            raise UsageError(f"{sha[:7]} changes no file that needs a declaration: there is nothing to record")
    elif sha:
        entries = [_Entry(sha, rel, None) for rel in chosen or [None]]
    else:
        _unrecorded(per, chosen, "is not among the files given")
        entries = [_Entry(None, rel, history.checked_blob(rel, args.at, HUM in values)) for rel in chosen]
    block = []
    for e in entries:
        block += ["", "[[attestations]]"] + [f'commit = "{e.commit}"'] * bool(e.commit)
        block += [f"path = {_toml_str(e.path)}"] * bool(e.path) + [f'blob = "{e.blob}"'] * bool(e.blob)
        block += [f"{k} = {_toml_value(v)}" for k, v in _entry_values(values, per, e.path).items()]
    target = _write_review(root, target_file, block) if target_file else _append_toml(root, block)
    more = _differing(values, per, [e.path for e in entries])
    if sha:
        what = " ".join(values[k] for k in given)
        scope = f"{len(entries)} file(s)" if per else f"{len(chosen)} file(s)" if chosen else "all its files"
        print(f"Attested the lines of {sha[:7]} in {scope} at {what} in {_shown(root, target)}{'.' * bool(more)}{more}")
        moved = [f"{e.path} (now {_named_files(sorted(now[e.path]))})" for e in entries
                 if e.path and now.get(e.path) and now[e.path] != {e.path}]
        if moved:
            # the entries name the files as the commit had them (contract 5.3): say where they are now
            print(f"Named as {sha[:7]} had them: {_named_files(moved)}")
        if left_out and not chosen:
            print(f"No entry for {_named_files(left_out)}: {sha[:7]} changed {'it' if len(left_out) == 1 else 'them'}, "
                  "but there is no such file that needs a declaration now (deleted since, or excluded)")
        return 0
    what = " ".join(values[k] for k in given)
    print(f"Attested {len(chosen)} file(s) at {what}" + (f" as of {args.at}" if args.at else "")
          + f" in {_shown(root, target)}{'.' * bool(more)}{more}")
    return 0


# ---------------------------------------------------------------- correct
def cmd_correct(args) -> int:
    """A [[commits]] entry in SIGNOFF.toml: a person's correction of a commit's declaration."""
    project = _open(args.root)
    root = project.root
    if not project.config.history.enabled:
        raise UsageError(f"corrections of commits need [history] in {FILENAME}: without it, the declarations are "
                         "static, declared by the annotations ('aisignoff annotate')")
    from .history import check_git
    check_git()  # it reads history: git's version is checked first, as wherever history is read
    sha = _git_out(root, "rev-parse", "--verify", "--quiet", f"{args.commit}^{{commit}}")
    if not sha:
        raise UsageError(f"{args.commit} is not a commit")
    chain = set(_landed_chain(project))
    if sha not in chain:
        raise UsageError(f"{args.commit} isn't a commit of the default branch's first-parent history (a commit inside a pull "
                         "request), which declares nothing: correct the merge or squash commit that landed it")
    values = _values(args)
    if not any(k in values for k in (GEN, HUM)):
        raise UsageError("give at least one level to correct (-g or -H): an AI review is never corrected in "
                         f"{FILENAME}, it is recorded in the review folder ('aisignoff attest --commit ... -a')")
    for level, names in ((GEN, ASSISTED), (HUM, REVIEWED)):
        if names in values and level not in values:
            raise UsageError(f"{names} without {level}")
    # the commit's message, corrected by the entry, must be a valid declaration, as lint will check it
    from .history import combine, parse_landed, pieces_from_values
    from .model import validate
    log = _git_out(root, "log", "-1", "--format=%an <%ae>%x00%B", sha, strip=False) or "\0"
    author, message = log.split("\0", 1)
    body = message.split("\n", 1)[1] if "\n" in message else ""
    pieces, _ = parse_landed(body, author, "the commit")
    for entry in project.config.commits:  # the corrections it has already, in their order, then this one
        from .history import commit_of_hash
        if commit_of_hash(root, entry.commit) == sha:
            pieces.update(pieces_from_values(entry.values, "an earlier correction", "commit"))
    pieces.update(pieces_from_values(values, "the correction", "commit"))
    # the correction is judged on the axes it sets, as lint judges it: the commit's other axes are history
    axes = set(pieces_from_values(values, "the correction", "commit"))
    keys = {LEVEL_KEYS[i] for i in axes}
    errors = [e for e in validate(combine([pieces.get(i) for i in range(3)]), gate=True)
              if not e.startswith("missing ") and keys & set(error_axes(e))]
    corrected = combine([pieces.get(i) for i in range(3)])
    errors += [e for e in _gate_command_problems(root, corrected, [None], axes=axes) if e not in errors]
    if errors:
        raise UsageError(f"the declaration of {sha[:7]} with this correction would be invalid: {'; '.join(errors)}")
    block = ["", "[[commits]]", f'commit = "{sha}"'] + [f"{k} = {_toml_value(v)}" for k, v in values.items()]
    target = _append_toml(root, block)
    print(f"Corrected {sha[:7]} ({' '.join(values[k] for k in (GEN, HUM) if k in values)}) in "
          f"{_shown(root, target)}")
    return 0


# ---------------------------------------------------------------- gc
def _table_spans(text: str, kind: str, count: int | None, name: str, why: str) -> tuple[list[str], dict]:
    """The lines of TEXT (at newlines only, as TOML and git read lines) and, for each [[kind]] table by its 1-based
    position, the range of its lines: from its header to the next header, without the comment lines right above
    that one. With COUNT (the number of [[kind]] entries TOML reads), a file whose headers don't match it (entries
    written another way, such as an inline array) raises ConfigError: its entries can't be told apart by line."""
    from .history import History
    lines = re.findall(r"[^\n]*\n|[^\n]+$", text)
    header = re.compile(r"^\s*\[")
    own = re.compile(History._HEADER.format(name=re.escape(kind)))
    starts = [i for i, line in enumerate(lines) if header.match(line)]
    if count is not None and sum(1 for i in starts if own.match(lines[i].rstrip("\r\n"))) != count:
        raise ConfigError(f"the [[{kind}]] entries of {name} aren't all written as [[{kind}]] tables, so {why}")
    spans, n = {}, 0
    for k, start in enumerate(starts):
        if not own.match(lines[start].rstrip("\r\n")):
            continue
        n += 1
        end = starts[k + 1] if k + 1 < len(starts) else len(lines)
        while end - 1 > start and lines[end - 1].lstrip().startswith("#"):
            end -= 1
        spans[n] = (start, end)
    return lines, spans


def remove_tables(text: str, kind: str, indices: set[int], count: int | None = None) -> str:
    """SIGNOFF.toml without the [[kind]] tables of these 1-based positions. A table runs from its
    header to the next header; comment lines right above the next header stay with that one. The
    header's key may be bare, "quoted" or 'quoted', as TOML allows. With COUNT (the number of
    [[kind]] entries TOML reads), a file whose headers don't match it (entries written another way,
    such as an inline array) raises ConfigError: its entries can't be told apart by line."""
    lines, spans = _table_spans(text, kind, count, FILENAME, "gc can't tell which lines to delete; delete them by hand")
    drop: set[int] = set()
    for n, (start, end) in spans.items():
        if n in indices:
            drop.update(range(start, end))
    kept = [line for i, line in enumerate(lines) if i not in drop]
    out: list[str] = []
    for line in kept:  # no runs of blank lines where tables were
        if line.strip() or not out or out[-1].strip():
            out.append(line)
    while out and not out[-1].strip():
        out.pop()
    return "".join(out).rstrip("\n") + "\n"


def cmd_gc(args) -> int:
    from .history import entry_identity
    project = _open(args.root)
    if not project.config.history.enabled:
        raise UsageError("gc needs [history]: without it, every entry counts as written")
    try:
        project.results()
    except ProjectError as e:
        raise UsageError(str(e))
    if not project.history_used:
        raise UsageError("gc needs the whole git history (a shallow clone?)")
    if project.history_problems:
        for p in project.history_problems:
            print(f"✗ {printable(p)}")
        raise UsageError("fix the problems lint reports first")
    own, files = dead_records(project)
    if not own and not files:
        print("Every record covers a line. Nothing to delete.")
        return 0
    text = None
    if own:  # the file without them, checked before anything is shown or written
        path = project.config.path
        before = project.config
        try:
            text = _read_as_is(path)
            for kind, cls, entries in (("attestations", True, before.attestations), ("commits", False, before.commits)):
                gone = {e.index for e in own if hasattr(e, "blob") == cls}
                if gone:
                    text = remove_tables(text, kind, gone, count=len(entries))
            # exactly those entries are gone, the rest as they were: what each covers (path, blob,
            # commit) and what it says, so that deleting the wrong one of two equal reviews fails
            new = load_text(text, path)
            want_a = [entry_identity(a) for a in before.attestations if not any(a is e for e in own)]
            want_c = [entry_identity(c) for c in before.commits if not any(c is e for e in own)]
            if [entry_identity(a) for a in new.attestations] != want_a \
                    or [entry_identity(c) for c in new.commits] != want_c \
                    or [(a.paths, a.precedence, a.values) for a in new.annotations] \
                    != [(a.paths, a.precedence, a.values) for a in before.annotations]:
                raise ConfigError("the entries left over aren't the ones expected")
        except ConfigError as e:
            raise UsageError(f"{e}; {FILENAME} was left unchanged")
    for e in own:
        print(f"{'would delete' if args.dry_run else 'deleted'} {FILENAME} {_describe_entry(e)}")
    for f in files:
        print(f"{'would delete' if args.dry_run else 'deleted'} {f}")
    # a reformatting commit covers the lines it touched with no record until it is in the ignore-revs file, which can
    # only be after it has landed: the records of those lines would be deleted in between
    print("A reformatting commit that isn't in the ignore-revs file yet makes the records of the lines it touched "
          "cover none: list it there first, then run gc.")
    if args.dry_run:
        return 0
    if text is not None:
        write_text(project.config.path, text)
    for f in files:
        (project.root / fs_name(f)).unlink()
    print(f"Deleted {len(own)} entr{'y' if len(own) == 1 else 'ies'} of {FILENAME} and {len(files)} record file(s). "
          "Their levels are unchanged; git history keeps them.")
    return 0


# ---------------------------------------------------------------- diff
def cmd_diff(args) -> int:
    from . import diff
    if args.json and args.markdown:
        raise UsageError("give --json or --markdown, not both")
    if args.files and args.depth is not None:
        raise UsageError("give --files or --depth, not both: --files gives one row per file")
    if args.depth is not None and args.depth < 0:
        raise UsageError("--depth must be 0 or more")
    project = _open(args.root)
    declared = _declared(args)
    try:
        data = diff.compute(project, args.base, declared, depth=1 if args.depth is None else args.depth,
                            by_file=args.files)
    except (diff.DiffError, ProjectError) as e:
        raise UsageError(str(e))
    if args.json:
        # what is wrong with the declaration of the change (the description, or the level options), as lint reports it
        problems = []
        if declared is not None:
            from .history import combine as _combine_pieces
            d = declared if isinstance(declared, Declaration) else _combine_pieces([declared.get(i) for i in range(3)])
            found = list(_pr(args).problems) + [e for e in validate(d, gate=True)
                                               if set(error_axes(e)) & {GEN, HUM}]
            problems = [f"the declaration of the change: {printable(e)}" for e in dict.fromkeys(found)]
        # and what lint reports about the repository (a record that points nowhere, a setting)
        problems += [printable(x) for x in project.history_problems]
        problems = list(data.get("problems", [])) + [x for x in dict.fromkeys(problems) if x not in data.get("problems", [])]
        print(json.dumps({**_json_header(), "mode": _mode(project), **data, "problems": problems}, indent=2,
                         ensure_ascii=False))
    elif args.markdown:
        print(diff.render_markdown(data))
    else:
        print(diff.render_text(data))
    return 0


# ---------------------------------------------------------------- badge
def percentages(counts: dict) -> dict:
    """Integer percentages that sum to 100 (largest-remainder method)."""
    total = sum(counts.values())
    exact = {k: 100 * v / total for k, v in counts.items()}
    result = {k: math.floor(x) for k, x in exact.items()}
    rest = 100 - sum(result.values())
    for k in sorted(exact, key=lambda k: exact[k] - result[k], reverse=True)[:rest]:
        result[k] += 1
    return result


def badge_json(label: str, counts: Counter, keys: list[str], color: str) -> dict:
    shown = {k: counts[k] for k in keys if counts[k]}
    if not shown:
        return {"schemaVersion": 1, "label": label, "message": "no files", "color": "lightgrey"}
    pct = percentages(shown)
    parts = [f"{k} {pct[k]}%" if pct[k] else f"{k} <1%" for k in shown]
    return {"schemaVersion": 1, "label": label, "message": " · ".join(parts),
            "color": "red" if counts["undeclared"] else color}


# badge --commits: the declarations of the merged changes, as the organisation's Signoff-Badges workflow
# publishes them (the file names, labels and colours its README badges link to)
COMMIT_BADGES = (  # file, label, levels, colour
    ("ai-generation.json", "AI generation", [*GENERATION, "unknown"], "4063D8"),
    ("ai-human-review.json", "human review", [*HUMAN, "unknown"], "389826"),
    ("ai-review.json", "AI review", [*AI, "unknown"], "9558B2"),
)


def commit_badge_json(label: str, counts: Counter, keys: list[str], color: str) -> dict:
    shown = {k: counts[k] for k in keys if counts[k]}
    if not shown:
        return {"schemaVersion": 1, "label": label, "message": "no declarations yet", "color": "lightgrey"}
    pct = percentages(shown)
    parts = [f"{k} {pct[k]}%" if pct[k] else f"{k} <1%" for k in shown]
    return {"schemaVersion": 1, "label": label, "message": " · ".join(parts), "color": color}


def cmd_badge_commits(args) -> int:
    from . import changes
    from .history import HistoryError
    root = Path(args.root)
    try:
        found = changes.count(root)
    except HistoryError as e:
        raise UsageError(str(e))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for (filename, label, levels, color), counts in zip(COMMIT_BADGES, (found.generation, found.human, found.ai)):
        (out / filename).write_text(json.dumps(commit_badge_json(label, counts, levels, color), ensure_ascii=False),
                                    encoding="utf-8")
        written.append(str(out / filename))
    for problem in found.problems:
        print(f"warning: {problem}", file=sys.stderr)
    if args.markdown:
        print(changes.summary_markdown(found), end="")
    else:
        print(f"{found.declared} of {found.commits} commits are declared. Wrote " + ", ".join(written))
    return 0


def cmd_badge(args) -> int:
    if args.commits:
        return cmd_badge_commits(args)
    if args.markdown:
        raise UsageError("--markdown goes with --commits")
    project = _open(args.root)
    project.landed = args.landed
    results = _results(project)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    suffix = "" if args.weight == "files" else f" ({args.weight})"
    if not project.history_used:
        suffix += " (self-declared)"  # static declarations: nothing checked them against history
    written = []
    for key, _, title, levels, filename, color in AXIS_INFO:
        counts = Counter()
        for r in results:
            for d, errors, w in weighted_parts(project.root, r, args.weight):
                counts[counted_level(d, errors, key)] += w
        label = {GEN: "AI generation", HUM: "human review", AIR: "AI review"}[key] + suffix
        (out / filename).write_text(json.dumps(badge_json(label, counts, [*levels, "undeclared"], color),
                                               ensure_ascii=False), encoding="utf-8")
        written.append(str(out / filename))
    counts = Counter()
    for r in results:
        for d, errors, w in weighted_parts(project.root, r, args.weight):
            counts[counted_findings(d, errors)] += w
    badge = badge_json("AI review findings" + suffix, counts, [*FINDINGS_LEVELS, UNREVIEWED], "2DA44E")
    if badge["message"] != "no files":
        # the flags: an open critical or major finding
        badge["color"] = "red" if counts["F3"] else "orange" if counts["F2"] else "2DA44E"
    write_text(out / FINDINGS_BADGE, json.dumps(badge, ensure_ascii=False))
    written.append(str(out / FINDINGS_BADGE))
    print("Wrote " + ", ".join(written))
    return 0


# ---------------------------------------------------------------- main
def _add_values(p: argparse.ArgumentParser, required: bool, axes: str = "GHA") -> None:
    """The level options of the axes a command may declare: G (generation), H (human review), A (AI review).
    SIGNOFF.toml never declares an AI review (0.31.0), so the commands that write it take no A; a record file never
    holds a person's review or a generation, so attest takes A and H, each into its own file."""
    if "G" in axes:
        p.add_argument("-g", "--generation", choices=GENERATION, required=required)
        p.add_argument("--assisted-by", action="append", metavar="TOOL", help="repeatable (G1-G3)")
    if "H" in axes:
        p.add_argument("-H", "--human", choices=HUMAN, required=required, help="human review level")
        p.add_argument("--reviewed-by", action="append", metavar="PERSON",
                       help="repeatable; the responsible human (always required)")
    if "A" in axes:
        p.add_argument("-a", "--ai", choices=AI, required=required, help="AI review level")
        p.add_argument("--ai-reviewed-by", action="append", metavar="MODEL", help="repeatable (A1-A3)")
        p.add_argument("--findings", choices=[NO_FINDINGS, *SEVERITIES], help=f"with -a A1, A2 or A3: the highest "
                       f"severity the review found ({FINDINGS}), which reports show as the findings level")
    p.set_defaults(**{k: None for k, axis in (("generation", "G"), ("assisted_by", "G"), ("human", "H"),
                                               ("reviewed_by", "H"), ("ai", "A"), ("ai_reviewed_by", "A"),
                                               ("findings", "A")) if axis not in axes})


def _add_history_options(p) -> None:
    _add_declare_from(p)
    p.add_argument("--base", metavar="REV", help="with --declare-from: the branch the pull request goes into "
                   "(a pull request into another branch than the default one declares nothing)")
    _add_landed(p)
    p.set_defaults(generation=None, human=None, ai=None, assisted_by=None, reviewed_by=None, ai_reviewed_by=None,
                   findings=None)


def _add_landed(p) -> None:
    p.add_argument("--landed", action="store_true", help="[history]: HEAD is a commit of the default branch, or "
                   "lands on it as it is (a merge queue's commit, a release): HEAD's first-parent history counts as the "
                   "default branch's")


def _add_declare_from(p) -> None:
    p.add_argument("--declare-from", metavar="FILE", help="declare the change from the text of its pull request "
                   "description (- for standard input), read as the merge or squash commit's message will be")
    p.add_argument("--author", metavar="NAME", help="with --declare-from: who the human review of a ticked "
                   "template is by (the pull request's author)")


def _check_options(args) -> None:
    """Values that would be silently ignored or misread: an empty --root (the current directory, also for the commands
    that write), empty paths and names, a negative --max-files, and options that badge --commits doesn't use."""
    if args.root == "":
        raise UsageError("--root is empty: name the project root (\".\" for the current directory)")
    for name in ("html", "since", "model", "out", "to", "title"):
        if getattr(args, name, None) == "":
            raise UsageError(f"--{name} is empty")
    if getattr(args, "max_files", 0) is not None and getattr(args, "max_files", 0) < 0:
        raise UsageError("--max-files must be 0 or more")
    if getattr(args, "command", None) == "badge" and getattr(args, "commits", False):
        if getattr(args, "landed", False) or getattr(args, "weight", "files") != "files":
            raise UsageError("badge --commits counts the merged changes: --landed and --weight don't apply to it")


def main(argv: list[str] | None = None) -> int:
    """The command line; what can't be written to stdout or stderr (a full disk, a closed pipe) makes the
    exit code 2, never Python's 120 at the exit or a traceback."""
    try:
        code = _main(argv)
        for stream in (sys.stdout, sys.stderr):
            stream.flush()
        return code
    except OSError:
        for fd in (1, 2):  # nothing more to say where it can't be said; and Python's own flush at the exit
            with contextlib.suppress(OSError, ValueError):
                os.dup2(os.open(os.devnull, os.O_WRONLY), fd)
        return EXIT_USAGE


def _parser() -> argparse.ArgumentParser:
    # only full option names: a new option in a later release must not make a prefix that a workflow uses ambiguous
    parser = argparse.ArgumentParser(allow_abbrev=False, prog="aisignoff", description="Declare and check AI generation (G0-G3), "
                                     "human review (H0-H3) and AI review (A0-A3) of the files in a repository.")
    parser.add_argument("--version", action="version", version=f"aisignoff {__version__}")
    parser.add_argument("--root", default=".", help="project root containing SIGNOFF.toml (default: .)")
    sub = parser.add_subparsers(dest="command", required=True)
    _add_parser = sub.add_parser
    sub.add_parser = lambda *a, **k: _add_parser(*a, allow_abbrev=False, **k)

    p = sub.add_parser("init", help=f"create {FILENAME}")
    _add_values(p, required=False, axes="GHA")
    p.add_argument("--history", action="store_true", help="turn on [history]: line-level declarations from git history")
    p.add_argument("--no-agents-md", action="store_true", help="don't add the section that points AI agents to "
                   "'aisignoff guide' to AGENTS.md (and to CLAUDE.md, if it exists)")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("lint", help="check that every file has a valid declaration")
    p.add_argument("--preview-topic", metavar="REV", help="with --base and --declare-from: check HEAD as a "
                   "two-parent CI merge preview of the target and the independently supplied topic tip")
    p.add_argument("--strict", action="store_true", help="also fail on warnings: annotations that match no file, "
                   "attestations that can't count, entries of the blame ignore file that declare levels")
    p.add_argument("--max-files", type=int, default=10, help="files listed per problem (default 10)")
    _add_history_options(p)
    p.add_argument("--allow-protected-change", action="store_true", help="with --base: allow protected settings changes")
    p.set_defaults(func=cmd_lint)

    p = sub.add_parser("protect", help="check protected changes against an independently supplied target",
                       description="Compare protected inputs. Exit 0 for no changes or not applicable, 1 for protected changes, 2 for an unusable comparison.")
    p.add_argument("--base", required=True, metavar="REV", help="trusted, freshly fetched target commit")
    p.add_argument("--preview-topic", metavar="REV", help="independently fetched topic for a merge preview")
    p.add_argument("--protect-path", action="append", metavar="PATH", help="additional trusted repository-relative protected path")
    p.set_defaults(func=cmd_protect)

    p = sub.add_parser("check-pr", help="evaluate candidate and protection against one committed proposal",
                       description="Emit independent candidate and protection results. The exit code is the candidate status: 0 valid, 1 refused, 2 unusable; a protected change can independently return protection status 1.")
    p.add_argument("--pr-number", type=int, help="independently verified host pull request number for the result")
    p.add_argument("--preview-topic", metavar="REV", help="required when HEAD is a merge preview: the commit of --topic")
    p.add_argument("--landing-branch", metavar="NAME", help="independently verified landing branch (refs/heads/NAME where a tag has the same name)")
    p.add_argument("--topic", metavar="REV", help="required: the independently fetched tip of the pull request's branch")
    p.add_argument("--protect-path", action="append", metavar="PATH", help="additional trusted repository-relative protected path")
    p.add_argument("--strict", action="store_true", help="also fail on warnings")
    p.add_argument("--max-files", type=int, default=10, help="files listed per problem (default 10)")
    _add_declare_from(p)
    p.add_argument("--base", metavar="REV", help="independently fetched landing target commit")
    p.set_defaults(func=cmd_check_pr, landed=False, generation=None, human=None, ai=None,
                   assisted_by=None, reviewed_by=None, ai_reviewed_by=None, findings=None)

    p = sub.add_parser("report", help="summary of the declarations")
    p.add_argument("--files", action="store_true", help="one line per file")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--tree", action="store_true", help="the level mix of each folder (with --files: and each file)")
    p.add_argument("--markdown", action="store_true", help="with --tree: a Markdown table, e.g. for a CI job summary")
    p.add_argument("--depth", type=int, metavar="N", help="with --tree: show folders down to depth N")
    p.add_argument("--weight", choices=["files", "lines"], help="with --tree: what the shares count (default files)")
    p.add_argument("--html", metavar="PATH", help="write an interactive folder report (a single HTML file)")
    p.add_argument("--title", help="title of the HTML report (default: the repository or folder name)")
    p.add_argument("--with-source", action="store_true",
                   help="with --html: embed the text of each file, for a line-by-line view in the report")
    p.add_argument("--since", metavar="BASE",
                   help="with --html: mark the lines changed since commit BASE, e.g. origin/main or the last release tag")
    _add_history_options(p)
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("annotate", help=f"declare files in {FILENAME}")
    p.add_argument("paths", nargs="+", help="files, directories or glob patterns (quote globs)")
    _add_values(p, required=True, axes="GH")
    p.add_argument("-a", "--ai", choices=AI, help="without [history] only: the AI review level (with "
                   "[history], an annotation's AI review is A0, and AI reviews come from record files only)")
    p.add_argument("--ai-reviewed-by", action="append", metavar="MODEL", help="without [history]: repeatable (A1-A3)")
    p.add_argument("--findings", choices=[NO_FINDINGS, *SEVERITIES], help="without [history]: with -a A1, A2 or A3, the "
                   "highest severity the review found")
    p.add_argument("--precedence", choices=["closest", "override"])
    p.set_defaults(func=cmd_annotate)

    p = sub.add_parser("attest", help="re-declare whole files as checked now, or the lines of a commit ([history])")
    p.add_argument("paths", nargs="*", help="files or directories (with --commit: optional, default all its files)")
    _add_values(p, required=False, axes="HA")
    p.add_argument("--report", metavar="PATH|URL", help=f"the report of the AI review ({REPORT}): the path of a file "
                   "you commit with the record, from the project root, or a link (required for A2 and A3)")
    p.add_argument("--finding", action="append", metavar="SEVERITY=PATH", help="with -a A1, A2 or A3, repeatable: the "
                   "findings of one file (none, trivial, minor, major, critical); --findings is that of every file "
                   "no --finding names")
    p.add_argument("--at", metavar="REV", help="attest the files as they were at this commit instead")
    p.add_argument("--commit", metavar="REV", help="attest only the lines this commit of the default branch landed "
                   "(a pull request's merge or squash commit), not the whole files")
    p.add_argument("--self", action="store_true", help="record the AI review (-a) of the change on this branch, before "
                   "the merge: one entry per file (those given, or every file the change changes), with its content "
                   "at HEAD; it covers the lines of the commit that lands it")
    p.add_argument("--to", metavar="FILE", help="for an AI review (-a only): the new record file in the review folder, "
                   "such as reviews/pull12.toml (default: <date>-<commit or file>.toml); a person's review (-H) goes "
                   "into SIGNOFF.toml")
    p.set_defaults(func=cmd_attest)

    p = sub.add_parser("correct", help=f"correct the declaration of a commit: a [[commits]] entry in {FILENAME} ([history])")
    p.add_argument("commit", metavar="REV", help="the commit that landed the lines (a pull request's merge or squash "
                   "commit, or a commit made on the default branch directly)")
    _add_values(p, required=False, axes="GH")
    p.set_defaults(func=cmd_correct)

    p = sub.add_parser("gc", help="delete the records that cover no line any more ([history])")
    p.add_argument("--dry-run", action="store_true", help="only list them")
    p.set_defaults(func=cmd_gc)

    p = sub.add_parser("diff", help="declarations of the lines changed since a commit")
    p.add_argument("base", help="the commit, branch or tag to compare with, e.g. origin/main")
    p.add_argument("--files", action="store_true", help="one row per file instead of per folder")
    p.add_argument("--depth", type=int, metavar="N", help="group by folders down to depth N (default 1)")
    p.add_argument("--markdown", action="store_true", help="a Markdown table, e.g. for a CI job summary")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    g = p.add_argument_group("declaring the change", "the generation and human review of changed lines that carry no "
                             "declaration of their own yet, e.g. from the pull request's template (an AI review is "
                             "recorded in a record file; without [history], it is the annotation's)")
    g.add_argument("-g", "--generation", choices=GENERATION)
    g.add_argument("-H", "--human", choices=HUMAN)
    g.add_argument("--assisted-by", action="append", metavar="TOOL")
    g.add_argument("--reviewed-by", action="append", metavar="PERSON")
    _add_declare_from(g)
    p.set_defaults(func=cmd_diff, ai=None, ai_reviewed_by=None)


    p = sub.add_parser("badge", help="write shields.io endpoint JSON files")
    p.add_argument("--out", default="badges", help="output directory (default: badges)")
    p.add_argument("--weight", choices=["files", "lines"], default="files")
    _add_landed(p)
    p.add_argument("--commits", action="store_true", help="count the declarations of the commits on HEAD's "
                   "first-parent history (merged pull requests) instead of the files: ai-generation.json, "
                   "ai-human-review.json and ai-review.json; needs no SIGNOFF.toml")
    p.add_argument("--markdown", action="store_true", help="with --commits: print a summary for a CI job summary")
    p.set_defaults(func=cmd_badge)

    p = sub.add_parser("guide", help="what an AI agent needs to know: the developer's or the reviewer's brief")
    p.add_argument("--role", choices=guide.ROLES, help="dev: the agent that writes the change and declares it; "
                   "review: the independent AI reviewer")
    p.add_argument("--base", metavar="REV", help="with --role: use this local commit as the target base")
    p.add_argument("--agents-md", action="store_true", help="add the section that points AI agents to this "
                   "command to AGENTS.md (created if missing) and to CLAUDE.md (if it exists), or update it")
    p.add_argument("--skills", nargs="?", const=True, metavar="DIR", help="write both guides as "
                   "Claude skills, aisignoff-dev and aisignoff-review (default DIR: .claude/skills)")
    p.set_defaults(func=cmd_guide)

    p = sub.add_parser("pr-body", help="print the pull request template to fill in: the repository's own, or its "
                       "owner's default from the owner's .github repository")
    p.add_argument("--template", metavar="NAME", help="a template of a PULL_REQUEST_TEMPLATE folder, by file name")
    p.add_argument("--remote", metavar="NAME", help="the git remote that names the owner (default: origin, else the "
                   "first remote)")
    p.add_argument("--offline", action="store_true", help="don't ask GitHub for the owner's default template")
    p.add_argument("--responsible", metavar="LOGIN", help="the pull request is opened by a bot account: add the line "
                   "\"Responsible person: @LOGIN\" naming the human who reviews it")
    p.add_argument("--bot", action="store_true", help="the pull request is opened by a bot account: add the "
                   "\"Responsible person\" line with a placeholder to fill in (without --bot or --responsible, it is "
                   "added when gh is signed in as a bot or a GitHub App)")
    p.add_argument("--model", action="append", metavar="NAME", help="tick the box of a model that wrote the change, "
                   "as the gate's ranking names it (\"Claude Opus 5\"), and fill in its effort; may be repeated")
    p.add_argument("--effort", metavar="EFFORT", help="the effort of --model (default: $AISIGNOFF_EFFORT, else "
                   "$CLAUDE_EFFORT, which Claude Code sets; Codex has it as model_reasoning_effort in its config.toml)")
    p.set_defaults(func=cmd_pr_body)

    p = sub.add_parser("template", help="write the pull request template with the model boxes of the gate's ranking "
                       "(for the organisation's .github repository, or the repository's own)")
    p.add_argument("--out", metavar="FILE", help="write it to FILE instead of standard output")
    p.set_defaults(func=cmd_template)

    return parser


def _main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    from .diff import DiffError
    from .gate import GateError
    from .history import HistoryError
    # UTF-8 output whatever the locale (which is no input of a result), and a name in another encoding (the
    # surrogates that stand for its bytes) written as an escape, so that --json stays valid UTF-8
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:  # started with the descriptor closed: nowhere to write to
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
        with contextlib.suppress(AttributeError, ValueError, OSError):
            getattr(sys, name).reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        _check_options(args)
        code = args.func(args)
        sys.stdout.flush()  # a write that fails at the end is the environment's (exit 2), not a silent exit 120
        return code
    except (UsageError, ConfigError, ProjectError, HistoryError, DiffError, guide.GuideError, GateError) as e:
        print(f"aisignoff {args.command}: {e}", file=sys.stderr)
        return EXIT_USAGE
    except BrokenPipeError:
        # the reader stopped (report --json | head): not an error, and nothing more to say
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        # a command whose exit code is its result (lint) can't pass because its reader stopped early: lint | head must
        # not hide a failure under set -o pipefail. The others ran and showed what they could
        return EXIT_USAGE if args.command in ("lint", "check-pr", "protect") else 0
    except OSError as e:
        # a file that can't be read or written: the environment, not the declarations. What can't be written
        # to stdout is dropped, so that Python's own flush at the exit doesn't fail again (exit 120)
        try:
            sys.stdout.flush()
        except (OSError, ValueError):
            with contextlib.suppress(OSError, ValueError):
                os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        where = f"{e.filename}: " if e.filename else ""
        print(f"aisignoff {args.command}: {where}{e.strerror or e}", file=sys.stderr)
        return EXIT_USAGE
    except KeyboardInterrupt:
        print(f"aisignoff {args.command}: interrupted", file=sys.stderr)
        return 130  # as a shell reports a command stopped by SIGINT
    except Exception:
        # a bug in aisignoff: never exit 1, which says that the declarations failed the check
        traceback.print_exc()
        print(f"aisignoff {args.command}: internal error in aisignoff {__version__}, a bug: please report it with "
              f"the traceback above at {ISSUES_URL}", file=sys.stderr)
        return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(main())
