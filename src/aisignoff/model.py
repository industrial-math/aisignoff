"""The G/H/A declaration scheme: levels, keys and completeness rules."""
from __future__ import annotations

import re

from dataclasses import dataclass, field

GENERATION = {
    "G0": "Human",
    "G1": "AI-assisted",
    "G2": "AI-generated",
    "G3": "AI-autonomous",
}
HUMAN = {
    "H0": "Plausibility check",
    "H1": "Tested",
    "H2": "Reviewed line by line",
    "H3": "Independently validated",
}
# AI review counts only what is independent of the generating session: what that session checks
# itself is part of generating (expected from G2 on), so it is A0. Each level includes the one below.
AI = {
    "A0": "No independent AI review",
    "A1": "Context-free check",
    "A2": "Check by a different model",
    "A3": "Validated by a different model",
}

# Canonical key names, as the PR check shows them in its job summary.
GEN, HUM, AIR = "AI-Generation", "Human-Review", "AI-Review"
ASSISTED, AI_REVIEWED, REVIEWED = "Assisted-by", "AI-Reviewed-by", "Reviewed-by"
LEVEL_KEYS = (GEN, HUM, AIR)
LIST_KEYS = (ASSISTED, AI_REVIEWED, REVIEWED)
KEYS = LEVEL_KEYS + LIST_KEYS
LEVELS = {GEN: GENERATION, HUM: HUMAN, AIR: AI}

# The three axes: each level key together with the list key that names who/what did it.
AXES = ((GEN, ASSISTED), (HUM, REVIEWED), (AIR, AI_REVIEWED))

ORDER = {k: i for i, k in enumerate([*HUMAN, *AI])}  # H0<H1<..., A0<A1<...


def canonical_key(name: str, keys=KEYS) -> str | None:
    """Return the canonical spelling of a declaration key (case-insensitive), or None."""
    for key in keys:
        if key.lower() == name.strip().lower():
            return key
    return None


def at_least(level: str, minimum: str) -> bool:
    return ORDER[level] >= ORDER[minimum]


# How severe a review's finding is, lowest first (docs/levels.md, after IEEE Std 1044-2009). A
# commit message or pull request description that declares A1, A2 or A3 says the highest severity
# the review found in the change itself, in a line "AI-Review-Findings: minor" ("none": no finding).
# The reviewer only reviews: it records what it found and changes nothing. A finding blocks
# nothing; it becomes the findings level of the lines that review covered (FINDINGS_LEVELS).
SEVERITIES = ("trivial", "minor", "major", "critical")
FINDINGS = "AI-Review-Findings"
NO_FINDINGS = "none"
# The report of an AI review, a key of its own in a record file's entry (0.59.0): a path of the repository or a URL.
# AI-Reviewed-by of a new entry names reviewing models only, so nothing has to tell a report from a model by its form.
REPORT = "AI-Review-Report"
# The AI reviews that give findings: every independent review, A1 included, so that a context-free
# check by the same model is a reference for what a different model (A2, A3) finds.
FINDINGS_REVIEWS = ("A1", "A2", "A3")

# The findings axis of reports: the highest finding the independent AI reviews (A1-A3) of a line left
# open, anchored at the last review of the deepest level (contract 5.5). F- is the default: no such
# review has covered the line since it last changed, or [history] ai-reviews-since reset them. A trivial finding has no effect on results or behaviour, so it counts as F0.
UNREVIEWED = "F-"
FINDINGS_AXIS = "Findings"  # its key in reports (AI-Review-Findings is the value a review gives)
FINDINGS_LEVELS = {
    "F0": "Reviewed, nothing open",
    "F1": "Minor finding open",
    "F2": "Major finding open",
    "F3": "Critical finding open",
}
_FINDINGS_OF = {NO_FINDINGS: "F0", "trivial": "F0", "minor": "F1", "major": "F2", "critical": "F3"}


def _shown(value: str) -> str:
    """A value in a message, quoted; with Python's escapes where a character wouldn't show (a
    non-breaking space after the colon looks like a valid level otherwise)."""
    return f"'{value}'" if value.isprintable() and " " not in value.strip(" ") else repr(value)


def findings_value(value: str) -> str:
    """A findings value as written, the way it is compared: "**None.**" and "**None**." are "none"."""
    before = None
    while before != value:  # emphasis and a final '.' or '!' in either order
        before, value = value, value.strip().strip("*_`").strip().rstrip(".!")
    return value.lower()


def valid_findings(value: str | None) -> bool:
    return value is not None and findings_value(value) in _FINDINGS_OF


def findings_level_of(value: str | None) -> str:
    """The findings level a valid findings value gives (F0-F3), else F-."""
    return _FINDINGS_OF.get(findings_value(value), UNREVIEWED) if value else UNREVIEWED


def findings_problems(level: str | None, value: str | None, required: bool = False) -> list[str]:
    """What is wrong with the AI-Review-Findings line VALUE (None: there is none) next to the AI
    review LEVEL. The line belongs to a review of A1, A2 or A3: next to A0 it isn't read, so a
    template's line filled in with "n/a" does no harm. required: A1-A3 must give it (the check
    before the merge). Any severity is valid: a finding is recorded, it blocks nothing."""
    if level not in FINDINGS_REVIEWS:
        return []
    if not value:
        if required:
            return [f"{level} needs a line '{FINDINGS}:' with the highest severity the review found in this change "
                    f"({NO_FINDINGS}, {', '.join(SEVERITIES)})"]
        return []
    if not valid_findings(value):
        return [f"invalid {FINDINGS} {value!r}: must be one of {NO_FINDINGS}, {', '.join(SEVERITIES)}"]
    return []


def worst_findings(values: list[str]) -> str:
    """The value that counts among several findings lines: an invalid one (so that it is reported),
    else the most severe. A line left empty counts only when no line is filled in."""
    filled = [v for v in values if v.strip()]
    if not filled:
        return values[-1] if values else ""
    rank = {NO_FINDINGS: 0, **{s: i + 1 for i, s in enumerate(SEVERITIES)}}
    return max(filled, key=lambda v: rank.get(findings_value(v), len(rank) + 1))


# ------------------------------------------------------------------ declarations
@dataclass
class Declaration:
    """The resolved declaration of one file or change."""

    generation: str | None = None
    human: str | None = None
    ai: str | None = None
    assisted_by: tuple[str, ...] = ()
    reviewed_by: tuple[str, ...] = ()
    ai_reviewed_by: tuple[str, ...] = ()
    source: str = "none"  # e.g. 'SIGNOFF.toml [2]', 'none'
    problems: list[str] = field(default_factory=list)  # parse problems found while reading it
    # the AI-Review-Findings value that counts for it (contract 5.5), as
    # written ("none", "minor", ...); None: there is none (findings level F-)
    findings: str | None = None

    _FIELDS = {GEN: "generation", HUM: "human", AIR: "ai",
               ASSISTED: "assisted_by", REVIEWED: "reviewed_by", AI_REVIEWED: "ai_reviewed_by"}

    @classmethod
    def from_mapping(cls, values: dict, source: str) -> "Declaration":
        def as_tuple(v):
            if v is None:
                return ()
            if isinstance(v, str):
                v = [v]
            return tuple(str(s).strip() for s in v if str(s).strip())

        kwargs = {}
        for key, attr in cls._FIELDS.items():
            v = values.get(key)
            kwargs[attr] = as_tuple(v) if key in LIST_KEYS else (v or None)
        findings = values.get(FINDINGS)
        return cls(**kwargs, source=source, findings=findings if isinstance(findings, str) and findings else None)

    def get(self, key: str):
        return getattr(self, self._FIELDS[key])

    def as_dict(self) -> dict:
        out = {}
        for key in KEYS:
            v = self.get(key)
            out[key] = list(v) if key in LIST_KEYS else v
        if self.findings is not None:
            out[FINDINGS] = self.findings
        out["source"] = self.source
        return out

    def short(self) -> str:
        return " ".join(v or "--" for v in (self.generation, self.human, self.ai))


class Problem(str):
    """A validation message and the axes it affects; the text remains display-only."""

    def __new__(cls, message: str, *axes: str):
        value = super().__new__(cls, message)
        value.axes = tuple(axes) or LEVEL_KEYS
        return value


def validate(d: Declaration, gate: bool = False, words: bool = True) -> list[str]:
    """Return the rule violations of a declaration (empty list = valid). A level is one of its axis, or missing:
    there is no placeholder (1.0).

    gate: the declaration is new, one that is about to be made (a pull request description before the
    merge, the lines of a change that hasn't landed, a command that writes it). Only then are the checks
    that judge words applied: that an AI review names a model that reviewed and isn't a self-check, and that
    A2 and A3 name one that didn't write the content. They recognise common ways of naming models and sessions,
    not all of them, so a declaration that has landed is never judged by them again: a release that recognises more never
    makes lint fail on history it accepted. words=False leaves out the comparison of model names by their
    words, where the gate's ranking names the models (gate.check).
    """
    if d.source == "none":
        return ["no declaration (not matched by SIGNOFF.toml)"]
    errors = list(d.problems)
    for key in LEVEL_KEYS:
        v = d.get(key)
        if v is None:
            errors.append(Problem(f"missing {key}", key))
        elif v not in LEVELS[key]:
            errors.append(Problem(f"invalid {key} {_shown(v)} (use {', '.join(LEVELS[key])})", key))

    # the checks below involve specific axes; an invalid level is in none of the level sets
    g, h, a = d.generation, d.human, d.ai
    if g in ("G1", "G2", "G3") and not [n for n in d.assisted_by if any(c.isalnum() for c in n)]:
        errors.append(Problem(f"{g} needs {ASSISTED} (tool and model)", GEN))
    if g == "G0" and d.assisted_by:
        errors.append(Problem(f"G0 means no AI was used, but {ASSISTED} is set", GEN))
    if h in HUMAN and not [n for n in d.reviewed_by if any(c.isalnum() for c in n)]:
        errors.append(Problem(f"{HUM} needs {REVIEWED} (the responsible human)", HUM))
    if a == "A0" and d.ai_reviewed_by:
        errors.append(Problem(f"A0 means no AI review, but {AI_REVIEWED} is set", AIR))
    if a in ("A1", "A2", "A3") and not [n for n in d.ai_reviewed_by if any(c.isalnum() for c in n)]:
        errors.append(Problem(f"{a} needs {AI_REVIEWED} (reviewing model and session)", AIR))
    elif a in ("A1", "A2", "A3") and gate:
        # a new claim needs one name that is a reviewer: a model, and no self-check
        named = [n for n in d.ai_reviewed_by if not names_report(n)]
        reviewers = [n for n in named if not mentions_self_check(n) and (not words or _model_words(n))]
        if named and all(mentions_self_check(n) for n in named):
            errors.append(Problem(f"{a} names only a self-check in {AI_REVIEWED}: what the generating session checks itself "
                                  "is no AI review (A0, the scale before version 4 called it A1)", AIR))
        elif not reviewers:
            what = "an AI review in a new session" if a == "A1" else "a review by a different model"
            errors.append(Problem(f"{a} is {what}, but {AI_REVIEWED} names no model that reviewed: name the reviewing "
                                  "model, e.g. \"GPT Sol 6.2 (OpenAI)\"", AIR))
        elif a != "A1" and words and all(_same_model(n, d.assisted_by) for n in reviewers):
            errors.append(Problem(f"{a} is a review by a different model, but {AI_REVIEWED} names only models that wrote it: "
                                  "a new session of a model that wrote it is A1", AIR))

    return errors


# hyphens of every kind ("self‑check" with U+2011, "same-session"), a space or nothing between the words
_DASH = r"[\s\-\u2010-\u2015\u2212]?"
_SELF_CHECK = re.compile(rf"self{_DASH}check|same{_DASH}session|generating{_DASH}session", re.I)
# "not the same session", "independent of the generating session", "without access to the ...": the
# words that say a review was *not* a self-check
_NEGATED = re.compile(r"\b(?:not|no|never|without|independent(?:ly)?\s+of|outside(?:\s+of)?|other\s+than|separate(?:ly)?\s+from|"
                      r"different\s+from|apart\s+from|instead\s+of|unlike|isn't|wasn't|rather\s+than)\b"
                      r"(?:\s+(?:the|a|an|any|that|of|to|from|access|its|their|in|with|by))*\s*$", re.I)


def mentions_self_check(text: str) -> bool:
    """Whether TEXT says it is a self-check, not negated."""
    return any(not _NEGATED.search(text[:m.start()]) for m in _SELF_CHECK.finditer(text))


REPORT_LINK = re.compile(r"https?://[^\s,;()<>]+", re.I)
REPORT_SUFFIXES = (".md", ".txt", ".pdf", ".rst", ".html", ".ipynb", ".tex", ".org", ".adoc")
# a folder and a file extension ("anthropic/claude-opus-5.5" has none: a version isn't one)
_REPORT_PATH = re.compile(r".*/.*\.[A-Za-z]\w*")


def names_report(name: str) -> bool:
    """Whether a name of AI-Reviewed-by starts with a link or a path instead of a model, in an annotation of static
    mode, which has no key for the report: it says where a report is, and is no reviewer. A new record entry never
    gets here with one (path_items)."""
    head = next((part.strip() for part in name.split(",") if part.strip()), "")
    return bool(REPORT_LINK.fullmatch(head) or _REPORT_PATH.fullmatch(head) or head.lower().endswith(REPORT_SUFFIXES))


def _items(name: str) -> list[str]:
    return [item.strip() for item in name.split(",") if item.strip()]


def _is_path(item: str, report: str | None) -> bool:
    """One rule, stricter than names need: a slash or a file's suffix is never part of a model's name, and neither is
    the report that the entry gives in its own key."""
    return "/" in item or "\\" in item or item.lower().endswith(REPORT_SUFFIXES) or item == report


def path_items(names, report: str | None = None) -> list[str]:
    """The comma-separated items of AI-Reviewed-by that are a path or a URL. A new record entry may have none: its
    report goes into AI-Review-Report."""
    return [item for name in names for item in _items(name) if _is_path(item, report)]


def reviewer_names(names, report: str | None = None) -> tuple[str, ...]:
    """The names of AI-Reviewed-by without their path_items: who reviewed, for every check that compares reviewers."""
    if not path_items(names, report):
        return tuple(names)
    kept = (", ".join(item for item in _items(name) if not _is_path(item, report)) for name in names)
    return tuple(name for name in kept if name)


_VERSION = re.compile(r"^v?\d[\w.]*$", re.I)
# words that don't tell models apart: vendors, providers, tools, modes ("Claude Code (Claude Opus 5.5), thinking")
_FILLER = frozenset("""anthropic openai google deepmind meta microsoft github xai mistralai ai inc
    code cli app desktop web api via with using in on by and the model agent mode thinking extended reasoning
    high medium low max effort preview latest
    aws amazon bedrock azure vertex openrouter foundry cloud copilot
    cursor windsurf cline aider zed jetbrains junie""".split())
# a family name alone doesn't name one model: "Claude" may be any of them
_FAMILY = frozenset("claude gpt chatgpt gemini llama mistral grok deepseek qwen".split())


# the tuning after a model's name, "[effort=xhigh]": how it ran, no part of which model it is. Only the gate's tiers
# read it (gate.parse_name)
_EFFORT = re.compile(r"\[(?:[^\[\]]*[;,])?\s*effort\s*=[^\[\]]*\]", re.I)


def _model_words(name: str) -> set[str]:
    """The words that name a model in "Claude Opus 5.5 (Anthropic), new session": what comes before
    the first comma, split at spaces, hyphens and slashes, without vendors, tools, version
    numbers and its effort. "claude-opus-5-5" and "anthropic/claude-opus-5.5" are "claude opus" as well."""
    name = _EFFORT.sub(" ", name).split(",")[0].casefold()

    # vendors, providers and tools are filler words, in brackets or not: "(Anthropic)", "(Amazon Bedrock)",
    # "via Vertex"; a model in brackets after a tool counts ("Cursor (GPT Sol)" is GPT Sol)
    return {w for w in re.findall(r"[^\W_]+(?:\.[^\W_]+)*", name) if not _VERSION.match(w) and w not in _FILLER}


def _same_model(reviewer: str, assisted: tuple[str, ...]) -> bool:
    """Whether an AI-Reviewed-by entry names a model of Assisted-by. Names are compared by their
    words, without vendor, tool and version: "Claude Opus (Anthropic)" wrote it, so "Claude Opus 5.5
    (Anthropic), new session", "Opus 5.5, new session", "claude-opus-5-5" and "Claude Opus 5.5
    Thinking" review it as the same model, and "Claude Fable" or "Claude Opus Pro" as a different one. Another version
    of a model is the same model. An Assisted-by value can list several models, separated by commas."""
    r = _model_words(reviewer)
    if not r:
        return False
    for m in (part for value in assisted for part in _EFFORT.sub(" ", value).split(",")):
        words = _model_words(m)
        if not words:
            continue
        if r <= words:  # the same words, or a short form of them ("Opus")
            return True
        if words <= r and r - words <= _FAMILY and words - _FAMILY:  # "Opus" wrote it, "Claude Opus" reviews
            return True
    return False


UNDECLARED = "undeclared"


def error_axes(error: str) -> tuple[str, ...]:
    """Axes carried by a problem; unclassified problems affect the whole declaration."""
    return error.axes if isinstance(error, Problem) else LEVEL_KEYS


def counted_level(d: Declaration, errors: list[str], key: str) -> str:
    """The level of one axis as report, diff and the badges count it: the declared level, or
    'undeclared' when that axis has none (missing or invalid) or an error is about it. An
    error about another axis leaves this one as declared."""
    level = d.get(key)
    if level not in LEVELS[key] or any(key in error_axes(e) for e in errors):
        return UNDECLARED
    return level


def counted_findings(d: Declaration, errors: list[str]) -> str:
    """The findings level as reports count it: F0-F3 from the findings that count (contract 5.5),
    F- when there are none, or the AI review isn't a valid A1, A2 or A3."""
    if counted_level(d, errors, AIR) not in FINDINGS_REVIEWS:
        return UNREVIEWED
    return findings_level_of(d.findings)


def axis_level(d: Declaration, errors: list[str], key: str) -> str:
    """The level of one axis as reports count it: counted_level, or counted_findings for FINDINGS_AXIS."""
    return counted_findings(d, errors) if key == FINDINGS_AXIS else counted_level(d, errors, key)


def unset(key: str) -> str:
    """What an axis counts where it has no level: undeclared, or for the findings F- (unreviewed)."""
    return UNREVIEWED if key == FINDINGS_AXIS else UNDECLARED


def counted_short(d: Declaration, errors: list[str]) -> str:
    return " ".join("--" if (v := counted_level(d, errors, key)) == UNDECLARED else v for key in LEVEL_KEYS)


_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")


def markdown(text: str) -> str:
    """TEXT as it is safe in a Markdown table and in the HTML around it."""
    return printable(text).replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")


def printable(text: str) -> str:
    """text with control characters escaped (\\n, \\x1b, ...), for terminal and CI log output: a
    file name with a newline must not start a line of its own (GitHub reads "::command::" lines)."""
    return _CONTROL.sub(lambda m: repr(m.group(0))[1:-1], text)
