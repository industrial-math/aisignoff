"""The gate: the rules a change has to meet before it lands, in a file of their own (0.28.0).

lint of the default branch trusts what has landed and checks the hard rules only. The gate checks what is
about to land (a pull request's description and the lines it adds, the record files a review adds) against
rules that a repository and its organisation may change at any time: which models may write code, at which
tier, and which reviews a path needs. Changing them can't break lint of history.

The rules come from two files:

- the organisation's default, aisignoff/gate.toml in its .github repository (GitHub's place for defaults,
  like the pull request template), read through GitHub's API when the gate has something to judge;
- the repository's own, .github/aisignoff-gate.toml, as the default branch has it (a protected setting: a pull
  request that changes it fails unless --allow-protected-change lets it, and is checked with the default branch's). Its models replace the organisation's of the same name and
  version, and its rules come after the organisation's: the last matching rule counts, as for annotations.

    version = 1
    inherit = true            # read the organisation's default too (the default)

    [[model]]                 # the ranking: which model environments may be used, and their tier
    name = "Claude Opus"
    vendor = "Anthropic"
    version = "6"             # 6, 6.1, 6.2.3, ...; "6.2" is 6.2 and 6.2.x only; no version: any
    tier = { medium = 2, high = 3, max = 3 }   # by effort (efforts not listed may not be used), or one number
    default-effort = "high"   # optional: what a name without an effort counts as (else the smallest tier)

    [[develop]]               # which environments may write a path: every model of Assisted-by
    path = "**"
    min-tier = 0

    [[review]]                # what an AI review (A1-A3) of a path needs, and the minimum levels
    path = "**"
    min-tier = 0              # the reviewer's tier at least
    tier-diff = 0             # the reviewer's tier at least the writer's highest + tier-diff
    min-human = "H1"          # optional minimum levels
    min-ai = "A1"

A model is named in Assisted-by and AI-Reviewed-by as the ranking names it, with its version, the vendor in
brackets and the tuning in square brackets: "Claude Opus 6 (Anthropic) [effort=high]". Without an effort, the
model's default-effort counts, or else its smallest tier. Both files must have, together, a rule for "**" of each kind,
and a [[model]] when a rule asks for a tier (min-tier or tier-diff above 0)."""
from __future__ import annotations

import re
import tomllib
import contextvars
from dataclasses import dataclass, field
from pathlib import Path

from .globbing import matches
from .model import AI, AI_REVIEWED, AIR, ASSISTED, GEN, GENERATION, HUM, HUMAN, Declaration, Problem, at_least

FILE = ".github/aisignoff-gate.toml"
ORG_FILE = "aisignoff/gate.toml"   # in the organisation's .github repository
FORMAT = 1
TOP_KEYS = {"version", "inherit", "model", "develop", "review"}
MODEL_KEYS = {"name", "vendor", "version", "tier", "default-effort"}
DEVELOP_KEYS = {"path", "min-tier"}
REVIEW_KEYS = {"path", "min-tier", "tier-diff", "min-human", "min-ai"}


class GateError(Exception):
    """The gate's rules can't be read or are invalid: the check can't run (exit code 2)."""


class DefaultUnreadable(GateError):
    """The organisation's default can't be read (GitHub can't be reached, or a required default isn't found): a
    state of the host, not of a gate file."""


class DefaultNotUnderstood(DefaultUnreadable):
    """The organisation's default is read, but this release doesn't understand it (a key or a kind of rule it doesn't
    know, a higher version): it stops the check like a default that can't be read, for every pull request. The way
    out is the maintainers' (raise the pin, or a commit to the default branch)."""


class DefaultMissing(DefaultUnreadable):
    """The gate file says inherit = "required", and the organisation's default isn't found: it stops the check like a
    default that can't be reached, since a token without access gets the same answer."""


@dataclass
class Model:
    name: str
    vendor: str | None
    version: tuple[int, ...] | None
    tiers: dict[str | None, int]   # effort -> tier; None: any effort (one number)
    source: str
    default_effort: str | None = None  # what a name without an effort counts as (else the smallest tier)

    def label(self) -> str:
        return label_of(self)

    def tier(self, effort: str | None) -> int | None:
        """The tier with this effort (None: the effort isn't declared, the smallest tier counts); None when
        the effort may not be used."""
        if None in self.tiers:
            return self.tiers[None]
        if effort is None:
            return self.tiers[self.default_effort] if self.default_effort else min(self.tiers.values())
        return self.tiers.get(effort)


REVIEW_LEVELS = ("A1", "A2", "A3")


@dataclass
class Rule:
    paths: list[str]
    min_tier: int = 0
    tier_diff: int = 0
    # a review rule's min-tier and tier-diff by AI review level (a number in the file: the same for each)
    by_level: dict = field(default_factory=dict)  # {"min-tier": {"A2": 2}, "tier-diff": {...}}
    min_human: str | None = None
    min_ai: str | None = None
    source: str = ""


@dataclass
class Gate:
    models: list[Model] = field(default_factory=list)
    develop: list[Rule] = field(default_factory=list)
    review: list[Rule] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    inherit: bool | str = True

    def rule(self, kind: str, path: str | None) -> "Rule":
        """The last rule of KIND that matches PATH; for None (a pull request's description as a whole), the last
        rule for "**" itself, since a rule for some files (even "*", the files of the root) isn't the change's."""
        found = None
        for r in (self.develop if kind == "develop" else self.review):
            if (path is None and "**" in r.paths) or (path is not None and any(matches(p, path) for p in r.paths)):
                found = r
        return found  # there is always one: a rule for "**" is required


# ---------------------------------------------------------------- names
@dataclass
class Named:
    """A model as Assisted-by or AI-Reviewed-by names it: "Claude Opus 6 (Anthropic) [effort=high], new session"."""
    name: str
    vendor: str | None
    version: tuple[int, ...] | None
    tunings: dict[str, str]


def label_of(entry: "Model | Named") -> str:
    """A model as a declaration names it, without its effort: "Claude Opus 6 (Anthropic)"."""
    version = ".".join(map(str, entry.version)) if entry.version else ""
    return " ".join(x for x in (entry.name, version, f"({entry.vendor})" if entry.vendor else "") if x)


def _head(text: str) -> str:
    """The text before the first comma outside brackets: the model, without how it reviewed."""
    depth = 0
    for i, c in enumerate(text):
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(depth - 1, 0)
        elif c == "," and depth == 0:
            return text[:i]
    return text


def parse_name(text: str) -> Named:
    head = _head(text).strip()
    tunings: dict[str, str] = {}
    m = re.search(r"\[([^\[\]]*)\]\s*$", head)
    if m:
        for part in re.split(r"[;,]", m.group(1)):
            if "=" in part:
                k, v = part.split("=", 1)
                if v.strip():
                    tunings[k.strip().lower()] = v.strip().lower()
        head = head[:m.start()].strip()
    vendor = None
    m = re.search(r"\(([^()]*)\)\s*$", head)
    if m:
        vendor = m.group(1).strip() or None
        head = head[:m.start()].strip()
    words = head.split()
    version = None
    if words and re.fullmatch(r"v?\d+(?:\.\d+)*", words[-1], re.I):
        version = tuple(int(x) for x in words[-1].lstrip("vV").split("."))
        words = words[:-1]
    return Named(" ".join(words), vendor, version, tunings)


def _parts(text: str) -> list[str]:
    """The models an Assisted-by value lists, separated by commas outside brackets ("A (X) [effort=high], B (Y)")."""
    out, depth, start = [], 0, 0
    for i, c in enumerate(text):
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(depth - 1, 0)
        elif c == "," and depth == 0:
            out.append(text[start:i])
            start = i + 1
    out.append(text[start:])
    return [p.strip() for p in out if p.strip()]


def _same(a: str | None, b: str | None) -> bool:
    return (a or "").casefold().split() == (b or "").casefold().split()


def same_entry(a: Model, b: Model) -> bool:
    """Two ranking entries are the same model: the same name and version (compared as the names of Assisted-by
    are), and the same vendor, or one of them gives none. A repository's entry replaces the organisation's one."""
    return (_same(a.name, b.name) and a.version == b.version
            and (not a.vendor or not b.vendor or _same(a.vendor, b.vendor)))


def names_entry(named: Named, entry: Model | Named) -> bool:
    """Whether a named model is one of ENTRY, an entry of the ranking or a template's box: the same name (and vendor,
    where both give one), and a version that starts with the entry's. An entry without a version takes any; a name
    without one is no model of an entry that has one, since it doesn't say which version wrote."""
    return (_same(entry.name, named.name)
            and not (entry.vendor and named.vendor and not _same(entry.vendor, named.vendor))
            and (entry.version is None
                 or (named.version is not None and named.version[:len(entry.version)] == entry.version)))


def closest(named: Named, entries: list) -> list:
    """The entries (of the ranking, or a template's boxes) that a named model is (names_entry) with the most specific
    version. They are of the same name and version, so several differ in their vendor only. A template can also give
    one box twice."""
    found = [e for e in entries if names_entry(named, e)]
    most = max((len(e.version or ()) for e in found), default=0)
    return [e for e in found if len(e.version or ()) == most]


def open_vendors(named: Named, found: list) -> list[str]:
    """The vendors to choose from (as the entries' labels) where a name without one is several of FOUND: nothing says
    which is meant, and their order in a file is no answer. Empty where there is nothing to choose."""
    if named.vendor or len({" ".join((e.vendor or "").casefold().split()) for e in found}) < 2:
        return []
    return sorted({label_of(e) for e in found})


def find(gate: Gate, named: Named) -> Model | None:
    """The ranking's entry for a named model: the one with the most specific version. None: there is none, or the name
    leaves open which vendor's it is (open_vendors)."""
    found = closest(named, gate.models)
    return found[0] if found and not open_vendors(named, found) else None


def environment(gate: Gate, text: str, role: str) -> tuple[Model | None, int | None, list[str]]:
    """(the entry, its tier, problems) of one name of Assisted-by (role "writer") or AI-Reviewed-by."""
    named = parse_name(text)
    choices = open_vendors(named, closest(named, gate.models))
    if choices:
        return None, None, [f"{text!r} names no vendor, and the gate's ranking has {' and '.join(choices)}: give the "
                            "vendor in brackets"]
    model = find(gate, named)
    if model is None:
        known = ", ".join(sorted({m.label() for m in gate.models})) or "none"
        return None, None, [f"{text!r} isn't a model of the gate's ranking (name it as the ranking does, with its "
                            f"version and vendor, e.g. \"Claude Opus 6 (Anthropic) [effort=high]\"; known: {known})"]
    effort = named.tunings.get("effort")
    tier = model.tier(effort)
    if tier is None:
        allowed = ", ".join(e for e in model.tiers if e)
        return model, None, [f"{model.label()} may not be used with effort {effort} (the ranking allows {allowed})"]
    return model, tier, []


# ---------------------------------------------------------------- checks
def check(gate: Gate, path: str | None, d: Declaration, scope: str = "all",
          axes: frozenset[int] | set[int] | None = None, *, qualify_review: bool = True) -> list[str]:
    """The gate's problems with a new declaration of PATH (None: the description as a whole, checked with the
    rules for "**"). scope "review": only its AI review is new (a review pull request's record of landed lines):
    the writers and the human review are history, which the gate doesn't judge; the writers only set the tier
    the reviewer needs, where the ranking knows them. AXES (0 generation, 1 human review, 2 AI review): only these
    are new (a [[commits]] correction of a landed commit), the others are history."""
    out: list[str] = []
    develop, review = gate.rule("develop", path), gate.rule("review", path)
    whole = scope == "all"
    new = (lambda axis: whole and (axes is None or axis in axes))
    # without a ranking (the files have no [[model]] yet), the minimum levels are all the gate can check: merge refuses
    # a rule that asks for a tier then
    ranked = bool(gate.models)
    writers: list[tuple[str, int | None]] = []  # (the model's name, its tier, None: not in the ranking)
    if d.generation in GENERATION and d.generation != "G0":
        # every model a value lists, as the word checks read it: one comma-separated value is several writers
        for name in (part for value in d.assisted_by for part in _parts(value)):
            if not ranked:
                writers.append((parse_name(name).name, None))
                continue
            model, tier, problems = environment(gate, name, "writer")
            writers.append((model.name if model is not None else parse_name(name).name, tier))
            if not new(0):
                continue  # landed: its name and tier are history
            out += [f"{ASSISTED}: {p}" for p in problems]
            if tier is not None and tier < develop.min_tier:
                out.append(f"{ASSISTED}: {name!r} is tier {tier}, below the tier {develop.min_tier} that the gate "
                           f"needs to write {path or 'this change'} ({develop.source})")
        if not writers and new(0):
            # G1-G3 needs the model that wrote it: a value with no model in it (", ") names none
            out.append(f"{d.generation} needs {ASSISTED} to name the model that wrote it")
    out = [Problem(message, GEN) for message in out]
    if new(1) and review.min_human and d.human in HUMAN and not at_least(d.human, review.min_human):
        out.append(Problem(f"the gate needs at least {review.min_human} for {path or 'this change'} (declared {d.human}; "
                           f"{review.source})", HUM))
    if new(2) and review.min_ai and d.ai in AI and not at_least(d.ai, review.min_ai):
        out.append(Problem(f"the gate needs at least {review.min_ai} for {path or 'this change'} (declared {d.ai}; "
                           f"{review.source})", AIR))
    before_review = len(out)
    if qualify_review and ranked and d.ai in ("A1", "A2", "A3") and (axes is None or 2 in axes):
        from .model import _same_model, mentions_self_check
        reviewers: list[tuple[Model, int, str]] = []
        for name in d.ai_reviewed_by:
            if mentions_self_check(name):
                continue  # no independent review: it gives no tier
            model, tier, problems = environment(gate, name, "reviewer")
            out += [f"{AI_REVIEWED}: {p}" for p in problems]
            if model is not None and tier is not None:
                reviewers.append((model, tier, name))
        if reviewers:
            min_tier = review.by_level.get("min-tier", {}).get(d.ai, 0 if "min-tier" in review.by_level else review.min_tier)
            diff = review.by_level.get("tier-diff", {}).get(d.ai, 0 if "tier-diff" in review.by_level else review.tier_diff)
            need = max([min_tier] + [t + diff for _, t in writers if t is not None])
            # one reviewer must meet both: of the tier needed, and for A2 and A3 another model than the writers
            # a writer the ranking doesn't know ("claude-opus-6") is compared by its words, as without a ranking
            other = [(m, t) for m, t, name in reviewers
                     if d.ai == "A1" or not (any(_same(m.name, w) for w, _ in writers)
                                             or (d.generation in GENERATION and d.generation != "G0"
                                                 and _same_model(name, d.assisted_by)))]
            if d.ai in ("A2", "A3") and writers and not other:
                out.append(f"{d.ai} is a review by a different model, but {AI_REVIEWED} names only models that wrote "
                           "it (by the gate's ranking): a new session of a model that wrote it is A1")
            elif other and max(t for _, t in other) < need:
                best = max(t for _, t in other)
                out.append(f"{AI_REVIEWED}: the reviewer is tier {best}, and the gate needs tier {need} for an {d.ai} "
                           f"review of {path or 'this change'} (min-tier {min_tier}, tier-diff {diff} over the writer's "
                           f"tier; {review.source})")
    out[before_review:] = [Problem(message, AIR) for message in out[before_review:]]
    return out


def judge(d: Declaration, rules: Gate | None, path: str | None = None, scope: str = "all",
          axes: frozenset[int] | set[int] | None = None, *, qualify_review: bool = True) -> list[str]:
    """Apply the hard rules and gate to a claim. A line's own aggregate A supplies only its minimum."""
    from .model import LEVEL_KEYS, error_axes, validate
    words = rules is None or not rules.models
    out = validate(d, gate=qualify_review, words=words)
    if axes is not None:
        # only what the declaration sets anew is judged (a correction): the commit's other axes are history
        wanted = {LEVEL_KEYS[i] for i in axes}
        out = [e for e in out if set(error_axes(e)) & wanted]  # an error that names no axis names all three
    if rules is not None:
        out += [e for e in check(rules, path, d, scope, axes, qualify_review=qualify_review) if e not in out]
    return out


# ---------------------------------------------------------------- reading the files
def parse(text: str, source: str) -> tuple[Gate, bool]:
    """A gate file: (its rules, whether it inherits the organisation's default)."""
    try:
        text.encode("utf-8")  # Committed files can contain surrogate-escaped bytes from Git.
        data = tomllib.loads(text.removeprefix("\ufeff"))
    except UnicodeEncodeError as e:
        raise GateError(f"{source}: not UTF-8 text, as TOML must be: {e}") from e
    except tomllib.TOMLDecodeError as e:
        raise GateError(f"{source}: invalid TOML: {e}") from e
    version = data.get("version")
    if isinstance(version, int) and not isinstance(version, bool) and version > FORMAT:
        raise GateError(f"{source}: 'version = {version}' needs a newer aisignoff than this one")
    if isinstance(version, bool) or not isinstance(version, int) or version != FORMAT:
        raise GateError(f"{source}: 'version = {FORMAT}' (the integer) is required")
    unknown = set(data) - TOP_KEYS
    if unknown:
        from .config import NEWER
        raise GateError(f"{source}: unknown key(s) {', '.join(sorted(unknown))} ({NEWER}; "
                        f"this version knows {', '.join(sorted(TOP_KEYS))})")
    inherit = data.get("inherit", True)
    if not isinstance(inherit, bool) and inherit != "required":
        raise GateError(f"{source}: 'inherit' must be true, false or \"required\"")
    gate = Gate(sources=[source])
    for n, m in enumerate(_tables(data, "model", source), start=1):
        where = f"{source} [[model]] {n}"
        _keys(m, MODEL_KEYS, where)
        name, vendor, version, tier = m.get("name"), m.get("vendor"), m.get("version"), m.get("tier")
        if not isinstance(name, str) or not name.strip():
            raise GateError(f"{where}: 'name' is required")
        if vendor is not None and not isinstance(vendor, str):
            raise GateError(f"{where}: 'vendor' must be a string")
        if version is not None and (not isinstance(version, str) or not re.fullmatch(r"\d+(?:\.\d+)*", version)):
            raise GateError(f"{where}: 'version' must be a string of numbers and dots, such as \"6\" or \"6.2\"")
        if isinstance(tier, bool) or not (isinstance(tier, int) or (isinstance(tier, dict) and tier)):
            raise GateError(f"{where}: 'tier' must be a number, or a table of efforts and numbers")
        tiers = {None: tier} if isinstance(tier, int) else {}
        if isinstance(tier, dict):
            for effort, t in tier.items():
                if isinstance(t, bool) or not isinstance(t, int):
                    raise GateError(f"{where}: the tier of effort {effort!r} must be a number")
                if effort.lower() in tiers:
                    # efforts are compared without case, so the file would give one effort two tiers
                    raise GateError(f"{where}: 'tier' gives the effort {effort.lower()!r} twice (efforts are compared "
                                    "without regard to case): keep one")
                tiers[effort.lower()] = t
        default = m.get("default-effort")
        if default is not None and (not isinstance(default, str) or default.lower() not in tiers):
            raise GateError(f"{where}: 'default-effort' must be one of the efforts of 'tier' "
                            f"({', '.join(e for e in tiers if e) or 'none: tier is one number'})")
        model = Model(name.strip(), vendor.strip() if vendor else None,
                      tuple(int(x) for x in version.split(".")) if version else None, tiers, where,
                      default.lower() if default else None)
        if any(same_entry(model, x) for x in gate.models):
            raise GateError(f"{where}: {model.label()} is in the ranking twice: each version has one tier "
                            "(entries with the same name and version are the same model, unless both give a "
                            "different vendor)")
        gate.models.append(model)
    for kind, keys in (("develop", DEVELOP_KEYS), ("review", REVIEW_KEYS)):
        for n, r in enumerate(_tables(data, kind, source), start=1):
            where = f"{source} [[{kind}]] {n}"
            _keys(r, keys, where)
            paths = r.get("path")
            paths = [paths] if isinstance(paths, str) else paths
            if not isinstance(paths, list) or not paths or not all(isinstance(p, str) and p for p in paths):
                raise GateError(f"{where}: 'path' is required: a glob or a list of globs")
            rule = Rule(list(paths), source=where)
            for key, attr in (("min-tier", "min_tier"), ("tier-diff", "tier_diff")):
                if key not in r:
                    continue
                value = r[key]
                if kind == "review" and isinstance(value, dict):
                    # by AI review level: { A1 = 0, A2 = 2, A3 = 2 }; a level not given needs 0
                    unknown = set(value) - set(REVIEW_LEVELS)
                    if unknown or any(isinstance(v, bool) or not isinstance(v, int) for v in value.values()):
                        raise GateError(f"{where}: '{key}' must be a number, or a table of A1, A2 and A3 with numbers")
                    rule.by_level[key] = dict(value)
                    continue
                if isinstance(value, bool) or not isinstance(value, int):
                    raise GateError(f"{where}: '{key}' must be a number" + (", or a table of A1, A2 and A3 with numbers"
                                                                             if kind == "review" else ""))
                setattr(rule, attr, value)
            for key, attr, levels in (("min-human", "min_human", HUMAN), ("min-ai", "min_ai", AI)):
                if key in r:
                    if not isinstance(r[key], str) or r[key] not in levels:
                        raise GateError(f"{where}: '{key}' must be one of {', '.join(levels)}")
                    setattr(rule, attr, r[key])
            getattr(gate, kind).append(rule)
    return gate, inherit


def _tables(data: dict, key: str, source: str) -> list[dict]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(t, dict) for t in value):
        raise GateError(f"{source}: '{key}' must be [[{key}]] tables")
    return value


def _keys(table: dict, allowed: set, where: str) -> None:
    unknown = set(table) - allowed
    if unknown:
        from .config import NEWER
        raise GateError(f"{where}: unknown key(s) {', '.join(sorted(unknown))} ({NEWER}; "
                        f"use {', '.join(sorted(allowed))})")


def merge(org: Gate | None, repo: Gate | None) -> Gate:
    """The organisation's default with the repository's file on top."""
    out = Gate()
    for g in (org, repo):
        if g is None:
            continue
        for m in g.models:
            # the repository's entry replaces the organisation's of the same model (same_entry), whatever vendor
            out.models = [x for x in out.models if not same_entry(x, m)] + [m]
        out.develop += g.develop
        out.review += g.review
        out.sources += g.sources
    for kind in ("develop", "review"):
        if not any("**" in r.paths for r in getattr(out, kind)):
            raise GateError(f"the gate ({', '.join(out.sources)}) has no [[{kind}]] rule for path = \"**\": add one, "
                            f"such as min-tier = 0, so that every file has a rule")
    if not out.models:
        for rule in out.develop + out.review:
            for key, plain in (("min-tier", rule.min_tier), ("tier-diff", rule.tier_diff)):
                if max(rule.by_level.get(key, {}).values(), default=plain) > 0:
                    # nothing has a tier, so the rule would let every model pass while it reads as a minimum
                    raise GateError(f"{rule.source}: '{key}' asks for a tier, but the gate ({', '.join(out.sources)}) "
                                    "has no [[model]] that has one: add the ranking, or leave the key out")
    return out


def committed_file(root: Path, rev: str) -> str | None:
    """The gate file in a committed tree. A missing blob is a required-input error."""
    from .history import _git
    entry = _git(root, "ls-tree", "-z", rev, "--", FILE)
    return _git(root, "show", f"{rev}:./{FILE}") if entry else None


def load(root: Path, base: str | None, fetch=None) -> Gate | None:
    """The gate's rules for a change into the default branch at BASE (its commit): the repository's file as
    BASE has it, on top of the organisation's default. None: neither exists (the gate then checks what aisignoff
    always checked, with the words of model names). Without BASE, the file as the work tree has it.

    The gate file is a protected setting (0.45.0): no pull request changes the rules it is checked with, so when the
    rules of BASE can't be used, the check stops for every pull request (GateError, exit code 2). The way out is the
    maintainer's: a commit to the default branch, or for the organisation's default a newer release or a reachable
    host."""
    repo_text = committed_file(root, base) if base else change_file(root)
    try:
        return rules(root, repo_text, fetch)
    except DefaultUnreadable:
        raise
    except GateError as e:
        if base is None:
            raise
        raise GateError(f"{e}. The gate's rules of the default branch can't be used, so no pull request can be "
                        f"checked: correct {FILE} by a commit to the default branch") from e


def change_file(root: Path) -> str | None:
    """The text of the gate file as the work tree has it (the change under check), None without one."""
    path = root / FILE
    try:
        return path.read_text(encoding="utf-8") if path.is_file() else None
    except UnicodeDecodeError as e:
        raise GateError(f"{FILE}: not UTF-8 text, as TOML must be: {e}") from e


def rules(root: Path, repo_text: str | None, fetch=None) -> Gate | None:
    """The rules of a repository's gate file of this text (None: there is none) on top of the organisation's
    default. GateError: the file is invalid, or together they have no catch-all rules; DefaultUnreadable: the
    organisation's default can't be read."""
    repo, inherit = (parse(repo_text, FILE) if repo_text is not None else (None, True))
    org = None
    if inherit:
        org_text = _org_default(root, fetch)
        if org_text is not None:
            try:
                org, _ = parse(org_text, f"the organisation's {ORG_FILE}")
            except GateError as e:
                # read, but not understood: it stops the check like a default that can't be read, for every pull
                # request; no pull request chooses its own rules because of it (contract 6.7)
                where = _org_where(root)
                raise DefaultNotUnderstood(
                    f"{e}. This aisignoff can't use the organisation's default "
                    f"({where[1] + '/.github: ' if where else ''}{ORG_FILE}), so no pull request can be checked: if "
                    "the default is valid, it needs a newer aisignoff. The maintainers raise the aisignoff pin, or set "
                    f"inherit = false in {FILE} by a commit to the default branch; else the organisation corrects "
                    "its default") from e
        elif inherit == "required":
            where = _org_where(root)
            if where is not None and where[0] != "github.com" and not _gh_signed_in(where[0]):
                raise DefaultMissing(f"{FILE} says inherit = \"required\", but the remote's host {where[0]} isn't "
                                        "github.com and gh isn't signed in to it, so there is no organisation's "
                                        "default: sign gh in to that host, or set inherit to true or false")
            # GitHub answers 404 also for a file the token may not read: with "required", that is no "no default"
            raise DefaultMissing(f"{FILE} says inherit = \"required\", but the organisation's default ({ORG_FILE} "
                                    "in its .github repository) can't be found: check that the token may read it")
    if repo is None and org is None:
        return None
    effective = merge(org, repo)
    effective.inherit = inherit
    return effective


_org_cache: dict = {}
_snapshot_cache = contextvars.ContextVar("aisignoff_gate_snapshot", default=None)


def _org_where(root: Path) -> tuple[str, str] | None:
    """(host, owner) of the organisation whose default applies, from the git remote; None without one."""
    snapshot = _snapshot_cache.get()
    if snapshot is not None:
        return snapshot["where"]
    from . import prbody
    url = prbody.remote_url(prbody.git_toplevel(root), None)
    return prbody.owner_of(url) if url else None


def _gh_signed_in(host: str) -> bool:
    from . import prbody
    return prbody.gh_signed_in(host)


def _org_default(root: Path, fetch=None) -> str | None:
    """The text of the organisation's default (None: there is none), from the owner the git remote names. A host
    other than github.com that gh isn't signed in to has none, as a repository without a remote: nothing could fetch
    it, and no request is made (a repository on GitLab or Forgejo checks with its own gate file)."""
    from . import prbody
    try:
        where = _org_where(root)
    except prbody.BadRemote as e:
        raise DefaultUnreadable(f"the organisation's default gate can't be looked up ({e}), so no pull request can be "
                                "checked: correct the URL with git remote set-url") from e
    if where is None:
        return None
    host, owner = where
    cache = _snapshot_cache.get()
    cache = _org_cache if cache is None else cache.setdefault("policies", {})
    if (host, owner) not in cache:
        try:
            body = (fetch or prbody.fetch_github)(host, f"{owner}/.github", ORG_FILE, True)
        except prbody.NotSignedIn:
            body = None
        except prbody.Unreachable as e:
            raise DefaultUnreadable(f"the organisation's default gate ({owner}/.github: {ORG_FILE}) can't be read "
                                    f"({e}), so no pull request can be checked: run the check where the host can be reached, or "
                                    f"set inherit = false in {FILE} by a commit to the default branch") from e
        try:
            cache[(host, owner)] = body.decode("utf-8") if body is not None else None
        except UnicodeDecodeError as e:
            raise DefaultNotUnderstood(f"the organisation's default gate ({owner}/.github: {ORG_FILE}) is not UTF-8 "
                                       "text, as TOML must be, so no pull request can be checked: the organisation "
                                       "must correct its default") from e
    return cache[(host, owner)]


def summary(gate: Gate, *, sources: bool = False) -> str:
    """The rules, for the guides of the agents."""
    lines = (["Models the gate allows (name them exactly so in Assisted-by and AI-Reviewed-by, with the effort):", ""]
             if gate.models else
             ["The gate has no ranking of models, so it asks for no tier. Name models as precisely as you can, with "
              "their version and vendor: it compares their names by the words."])
    def provenance(source: str) -> str:
        return f" ({source})" if sources and source else ""

    for m in gate.models:
        tiers = (f"tier {m.tiers[None]}" if None in m.tiers else
                 ", ".join(f"effort {e}: tier {t}" for e, t in m.tiers.items())
                 + (f"; without an effort: {m.default_effort}" if m.default_effort else "; without an effort: the smallest"))
        lines.append(f"- `{m.label()} [effort=...]`: {tiers}{provenance(m.source)}")
    lines += ["", "Rules by path (the last matching rule counts):", ""]
    for kind in ("develop", "review"):
        for r in getattr(gate, kind):
            def shown(key, plain):
                levels = r.by_level.get(key)
                return ", ".join(f"{k} {v}" for k, v in levels.items()) if levels else str(plain)
            what = [f"min-tier {shown('min-tier', r.min_tier)}"]
            if kind == "review":
                what.append(f"tier-diff {shown('tier-diff', r.tier_diff)}")
                what += [f"{k} {v}" for k, v in (("min-human", r.min_human), ("min-ai", r.min_ai)) if v]
            lines.append(f"- {kind} `{', '.join(r.paths)}`: {', '.join(what)}{provenance(r.source)}")
    return "\n".join(lines) + "\n"


def model_boxes(gate: Gate) -> str:
    """The model boxes of a pull request template, one per model of the ranking, with the efforts it allows."""
    lines = []
    efforts = []
    for m in gate.models:
        lines.append(f"- [ ] **{' '.join(x for x in (m.name, '.'.join(map(str, m.version or ()))) if x)}**"
                     + (f" ({m.vendor})" if m.vendor else "") + " [effort=]")
        allowed = [e for e in m.tiers if e]
        if allowed:
            efforts.append(f"{m.label()}: {', '.join(allowed)}")
    defaults = [f"{m.label()}: {m.default_effort}" for m in gate.models if m.default_effort]
    empty = (f"Left empty, it counts as the default effort ({'; '.join(defaults)}), or else the model's smallest "
             "tier." if defaults else "Left empty, the model's smallest tier counts.")
    hint = ([f"<!-- The efforts the gate allows: {'; '.join(efforts)}. {empty} -->"] if efforts else [])
    return "\n".join(hint + lines + ["- [ ] **Other:** "]) + "\n"


def template(gate: Gate) -> str:
    """The pull request template of aisignoff, with the model boxes of the gate's ranking: for an organisation's
    .github repository (aisignoff template --out .github/PULL_REQUEST_TEMPLATE.md)."""
    from importlib.resources import files
    text = files("aisignoff").joinpath("templates", "pull_request_template.md").read_text(encoding="utf-8")
    return text.replace("{{models}}", model_boxes(gate))


INIT_TEXT = '''# The gate: the rules a pull request has to meet before it lands (aisignoff >= 0.28). lint of the default
# branch never reads this file, so changing it can't break the check of history. See the documentation, "The gate".
version = 1
inherit = true   # the organisation's default too: aisignoff/gate.toml in its .github repository ("required": it must be readable)

# The ranking of the models that may be used, here or in the organisation's default. Without one, no rule may ask for
# a tier, and the gate checks only min-human and min-ai:
# [[model]]
# name = "Claude Opus"
# vendor = "Anthropic"
# version = "6"
# tier = { medium = 2, high = 3, max = 3 }

[[develop]]   # which models may write a path: every model of Assisted-by needs this tier
path = "**"
min-tier = 0

[[review]]    # what an AI review of a path needs: the reviewer's tier, by level, and over the writer's with tier-diff
path = "**"
min-tier = 0
# min-tier = { A1 = 0, A2 = 2, A3 = 2 }   # instead, with a ranking: a review by a capable model (A2, A3) needs tier 2
tier-diff = 0
'''


def init_text(root: Path) -> tuple[str, str | None]:
    """The gate file aisignoff init writes, and a note about it. The catch-all rules for "**" are written only when
    there is no organisation's default: the repository's rules come after the organisation's and the last matching
    rule counts, so a "**" rule here would replace every rule of the default, for every path. With a default (or one
    that can't be read now), they are written as comments, to uncomment when the repository wants its own."""
    try:
        org = _org_default(root)
    except GateError:
        org, unread = None, True
    else:
        unread = False
    if org is None and not unread:
        return INIT_TEXT, None
    head, rules = INIT_TEXT.split("[[develop]]", 1)
    rules = "[[develop]]" + rules
    commented = "".join(f"# {line}" if line.strip() else line for line in rules.splitlines(True))
    why = ("# The organisation's default has the rules for every path (\"**\"). A rule here comes after its rules and\n"
           "# replaces them for the paths it matches: uncomment these to replace all of them for this repository.\n"
           if not unread else
           "# The organisation's default couldn't be read when this file was written. If the organisation has none,\n"
           "# uncomment these rules: the gate needs a rule for \"**\" of each kind.\n")
    note = ("the organisation's default gate applies: the catch-all rules in the repository's gate file are comments, "
            "since they would replace all of its rules" if not unread else
            "the organisation's default gate couldn't be read: the catch-all rules in the repository's gate file are "
            "comments; uncomment them if the organisation has no default")
    return head + why + commented, note

