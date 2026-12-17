# Levels and findings

This page defines the levels. A declaration gives one level per axis, plus the names behind it. A repository or an organisation may say more in its own contributing guidelines, such as which reviews it expects, but the meaning of a level is the one given here.

## The three axes

| Axis | Key | Levels | Names key |
|---|---|---|---|
| Generation | `AI-Generation` | **G0** Human · **G1** AI-assisted · **G2** AI-generated · **G3** AI-autonomous | `Assisted-by`: the AI tools and models that wrote it |
| Human review | `Human-Review` | **H0** Plausibility check · **H1** Tested · **H2** Reviewed line by line · **H3** Independently validated | `Reviewed-by`: the responsible human |
| AI review | `AI-Review` | **A0** No independent AI review · **A1** Context-free check · **A2** Check by a different model · **A3** Validated by a different model | `AI-Reviewed-by`: the reviewing model, and how |

For generation, declare the highest level of any substantial part. The two review axes are cumulative: a level says that everything below it was done too, so declare the highest one completed.

## Generation: G0 to G3

From G2 on, the generating AI is expected to check its own work: run the tests, reread the result. That is part of generating, not an AI review.

| Level | Meaning | Code | Research and writing |
|---|---|---|---|
| **G0** Human | Written by a person, without AI | Typed by a person. Formatters, linters and code generators that follow fixed rules don't count | Text, derivations, analysis and figures by a person. Spelling and grammar tools don't count |
| **G1** AI-assisted | A person wrote it; AI suggested or edited parts | Completions; a function or fix suggested in a chat and adapted; an AI refactoring of code a person wrote | AI polished the language, suggested a structure, a proof idea or literature. The argument, the numbers and the wording are the author's |
| **G2** AI-generated | AI wrote substantial parts; a person directed the work step by step and edited the result | AI wrote functions or modules to a person's design, over several rounds the person steered | AI drafted sections, carried out a derivation, wrote the analysis script or made a figure. The person set the question and the method |
| **G3** AI-autonomous | An agent produced it largely end to end from a goal | An agent implemented a feature with its tests from an issue or a short instruction | An agent ran the study: chose the method, ran the computations and wrote it up |

## Human review: H0 to H3

`Reviewed-by` names the person who did the review and is responsible for the content.

| Level | Meaning | Code | Research and writing |
|---|---|---|---|
| **H0** Plausibility check | A named person takes responsibility and has looked at the result as a whole: it does what was asked and looks plausible | Read the description and skimmed the change; the checks are green; the behaviour looks right | Read the summary and the main results; magnitudes, units and trends are plausible |
| **H1** Tested | H0, and ran it or reproduced the key results in person, and read the important parts | Ran the tests and the main use case; read the core logic and the public interface | Reran the script or recomputed the key numbers; checked the central step of the argument; checked that the key references exist and say what is claimed |
| **H2** Reviewed line by line | H1, and read and understood every line | Every changed line, tests included; edge cases and error paths thought through | Every sentence, formula and proof step; every reference; every figure and table against its data |
| **H3** Independently validated | H2, and confirmed by means that don't depend on the work itself | Own new tests, a benchmark or a reference implementation; or a second person's line-by-line review | The result reproduced another way (another ansatz, other code, a known limit); or checked by a second qualified person |

## AI review: A0 to A3

The AI review axis counts only review that is independent of the session that wrote the content. Each level is the one below it plus one more kind of independence. `AI-Reviewed-by` names the reviewing model and how it reviewed; for A2 and A3, `AI-Review-Report` gives [the report](reviews.md#the-report-of-a-review).

| Level | Meaning | Code | Research and writing |
|---|---|---|---|
| **A0** No independent AI review | Nothing, or only the generating session's own checks | The agent ran its own tests; or no AI looked at it | The session reread its own draft; or no AI looked at it |
| **A1** Context-free check | A new session, without the generating conversation, reviewed everything its record covers (the whole diff of each file it names, or the whole file) | Reads the full diff against the task; looks for bugs, missed cases and unclear code; runs the existing tests | Reads the full text; checks each step of the argument, that numbers agree between text, tables and figures, and that references exist |
| **A2** Check by a different model | A1, done by a different, capable model, which commits a review report | As A1, and the report | As A1, and the report |
| **A3** Validated by a different model | A2, and the reviewer produced new evidence and commits it with the report | Writes and runs new tests, edge cases or benchmarks, or compares with a reference implementation. The new tests and scripts are committed | Recomputes or derives the result another way, recreates plots with another method, proves it with a different ansatz, or searches for counterexamples. The scripts and derivations are committed |

The terms:

- **Context-free:** the reviewer gets the content and the task, not the generating conversation and not the author's conclusions. A subagent with a fresh context counts. A second model that reviews inside the generating conversation, with its context, doesn't: that is A0.
- **What it covers:** a review is of what its record covers. A1 is a new session, without the generating conversation, that reviewed everything its entries cover: for a `self` entry or a `commit` + `path` entry, the whole diff of that file in that change; for a `commit` entry without a `path`, the whole diff of the commit; for an entry of a file's content, the whole file. A reviewer who read part of a change names the files it read, and each of those is reviewed at the level declared. The AI review of a change as a whole is the lowest of the highest `self` reviews over files in which it lands a line or unit. A file without an entry, an overridden file, or an empty population gives A0. A pure rename, a mode-only edit and a deletion alone land nothing. Adding an empty file or emptying a file contributes one unit. Whitespace, ignored commits and text after binary content follow the line attribution rules. `lint` and `report --json` show this level for a pull request. `badge --commits` counts it for a landed commit. The gate applies each landing path’s minimum to the change’s own entries. An edited override uses only G and H. A2 and A3 add to A1 what their rows say.
- **Different model:** a model that is not named in `Assisted-by`. Another model of the same vendor counts (Fable reviewing Opus); another version of the same model doesn't. For G0 content, every model is a different one.
- **Capable:** what the `[[review]]` rules of the repository's [gate](gate.md) require of the reviewer for the path, by the tiers of its ranking. Tier 2 for A2 and A3, and at least the tier of the model that wrote the content (`tier-diff = 0`), is what the gate file of `aisignoff init` suggests once there is a ranking; a repository and its organisation set their own. The check before the merge enforces them; `lint` of what has landed doesn't judge capability. Without a ranking, the [model tiers](gate.md#model-tiers-as-a-guideline) are the guideline.

### The record of a review

- **A2: one report,** with only the results. It is committed with the change (for example `reviews/pull12.md`) or linked.
- **A3: everything.** The same report, and with it what the reviewer produced: the new tests, benchmarks, scripts or derivations.
- **A1** needs no report, but gives its findings like A2 and A3 ([below](#the-record-of-a-review)), so that a check by the same model is a reference for what a different model finds.

**The reviewer only reviews.** It reports what it found and changes nothing in the content it reviews: a reviewer that fixes what it found has written part of the content, so it is no longer independent of it, and the next review would need yet another model. The fixes are the author's, in the same change or a later one, and a later review checks them.

What a report looks like is up to the repository or its organisation, and so is checking it: aisignoff never reads one. [`examples/review-report.md`](https://github.com/industrial-math/aisignoff/blob/main/examples/review-report.md) is a template to start from. Whatever the form, a report should keep two things apart:

- **Findings in this change:** what the change itself introduces or makes worse, each with its severity ([below](#severity)).
- **Outside this change:** problems the reviewer met that were there before, of any severity, each with the reason why the change isn't its cause. They don't count towards the highest finding. A maintainer reads this part to see that it really is separate.

The record of the review carries everything aisignoff needs to know about it: an entry of a record file in the [review folder](reviews.md#the-review-folder) (`reviews/`), never the description of the pull request. `AI-Reviewed-by` names the model, such as `GPT Sol 6.2 (OpenAI)`, and `AI-Review-Report` gives the report, such as `reviews/pull12.md`. `AI-Review-Findings` of an entry gives the most severe finding in what the entry covers, or `none`. A review may give different findings to different files of the change: `aisignoff attest --self -a A2 --findings none --finding major=src/solver.py` records `major` for that file and `none` for the others. The finest unit is a file of a commit; the report names the lines. The reviewer of a pull request adds it to the pull request's branch with the report (`aisignoff attest --self`), one entry per file it reviewed, with that file's content as reviewed, as the review of what the commit that will land it lands in the file:

```toml
[[attestations]]
commit = "self"
path = "src/solver.py"
blob = "4f1c0e3d9a7b8c6d5e4f3a2b1c0d9e8f7a6b5c4d"
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI)"
AI-Review-Report = "reviews/pull12.md"
AI-Review-Findings = "minor"
```

A review of A1 gives the same findings and needs no report: `AI-Reviewed-by` names the model and how it reviewed, such as `Claude Opus 5.5 (Anthropic), new session`. What a context-free check by the model that wrote the content finds is the reference for the findings of a different model at A2 and A3. The reports themselves are in the review folder too, which needs no declaration.

A review can also land later, in a pull request of its own that only adds a record file and its report to the review folder, naming the commit or file content it reviewed ([Reviews](reviews.md)).

Reports show findings per line. The pull request summary also shows the most severe raw finding of any of its `self` entries, including entries that land no line. At A0, the reviewer list is empty and the finding remains visible. A summary finding assigns no finding to an individual line. A finding is recorded, not a threshold: a change with a major finding can be merged, and its lines show the finding until a later review finds it fixed ([Findings](#findings-f0-to-f3)).

### Severity

| Severity | Meaning | Code | Research and writing |
|---|---|---|---|
| **critical** | The work fails its purpose, or does harm | Data loss or corruption, a security hole, a crash or wrong results in the main use case | A central result or conclusion is wrong; a proof fails; data are misused |
| **major** | A wrong result or behaviour in a case that matters, with no easy way around it | A wrong result for a supported input; a broken feature; a missing check that lets invalid input through | A wrong number, formula or figure that a reader would rely on; a gap in an argument; a reference that doesn't say what is claimed |
| **minor** | A limited effect, or an easy way around it | A wrong result in a rare edge case; a misleading error message; a missing test | An imprecise statement; an inconsistency between text and table that doesn't change a result |
| **trivial** | No effect on results or behaviour | Naming, style, comments, typos | Wording, layout, typos |

The four levels follow the severity of IEEE Std 1044-2009, the standard classification for software anomalies (critical, major, minor, inconsequential; its "blocking" counts as critical here) and of bug trackers such as Bugzilla. A security finding takes its level from its [CVSS](https://www.first.org/cvss/) rating: critical and high are critical, medium is major, low is minor.

Before the merge, a record entry that a pull request adds needs its findings, and A2 and A3 their report in `AI-Review-Report`: a link, or a file the change adds or modifies ([The check before the merge](pull-requests.md)). Any severity passes. An invalid value (`AI-Review-Findings = "high"`) in a record file is a configuration error.

aisignoff doesn't read the findings themselves: whether one was rated correctly, and whether it really lies outside the change, stays with the people who declare it.

## Findings: F0 to F3

Reports show a fourth axis next to the three that are declared: what the independent AI reviews of a line left open, the deepest of them first. No one declares it as such; it follows from the `AI-Review-Findings` of the recorded reviews.

| Level | Meaning |
|---|---|
| **F-** Not reviewed | The line has no applicable independent findings, or its AI review does not count as a valid A1–A3. Reviews reset by [`ai-reviews-since`](reviews.md#starting-fresh) are outside the calculation. |
| **F0** Reviewed, nothing open | The last review of the deepest level that gave findings, and every review after it, found nothing, or only trivial findings |
| **F1** Minor finding open | The worst finding since that review is minor |
| **F2** Major finding open | The worst finding since that review is major |
| **F3** Critical finding open | The worst finding since that review is critical |

These per-line findings follow the code through history.

- **A review sets the lines it covered:** a record entry of an A1–A3 review gives its findings to the lines it covers (a review may give each file of the change its own findings); a change's own review, its `self` record, to the lines the commit that lands it lands in each file it names. In history mode, use `SIGNOFF.toml` to reset every AI review up to one commit ([Starting fresh](reviews.md#starting-fresh)).
- **A new line with no covering review that gave findings is F-.** A previously recorded content review can still cover an exact restoration in the same file sequence. See the guidance on fixing a finding ([Fixing a finding](reviews.md#how-reviews-combine)). A `self` entry claims every landing line in its file. The binding check refuses an entry whose path or blob fails to match the committed candidate ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)).
- **The deepest review anchors the findings,** and later reviews can only add to them: a review clears a finding only when it is at least as deep as the anchor, the last commit that recorded the deepest review of the line that gave findings; the reviews one commit records count at once ([How reviews combine](reviews.md#how-reviews-combine)).
- A valid A1–A3 review without a findings line contributes to the AI level and reviewer names. It is absent from the findings calculation. In history mode a line’s owner supplies no independent findings.

F- (unreviewed) and F2 or F3 (a known open problem) are the two that need attention: the [report](report.md#the-interactive-report) shows both as figures at the top. The findings are per line as far as the review's commit or attestation reaches; a finding that names its lines can't narrow them further, since aisignoff never reads the report.

## What a valid declaration needs

| Key | Needed |
|---|---|
| `AI-Generation`, `Human-Review`, `AI-Review` | always; with `[history]`, neither `SIGNOFF.toml` nor a commit message or description gives `AI-Review`: an annotation's and a message's AI review is A0, and record files of the review folder give A1–A3 |
| `Reviewed-by` | always (every level of human review has a responsible person) |
| `Assisted-by` | for G1–G3; not allowed with G0 |
| `AI-Reviewed-by` | for A1–A3; not allowed with A0 |
| `AI-Review-Report` | for a new A2 or A3 in a record file; optional for A1 |

Before the merge, the check of a pull request (`lint --declare-from`, and the lines of a change that hasn't landed) also fails on declarations that contradict the definitions:

- **An AI review names a model that reviewed.** A1–A3 whose `AI-Reviewed-by` names no model, such as a vendor alone (`Anthropic`). A1 may name the model that wrote the content, in a new session.
- **A self-check is A0.** A1–A3 whose `AI-Reviewed-by` names only a self-check, the same session or the generating session.
- **A2 and A3 need a different model.** A2 or A3 whose `AI-Reviewed-by` names only models from `Assisted-by`. A new session of a model that wrote the content is A1. For a change, `Assisted-by` is its description's and `AI-Reviewed-by` that of its `self` records.

These checks judge words: they compare model names by their words, without vendors, providers and tools (`Claude Opus 5.5 (Amazon Bedrock)`, `Cursor (Claude Opus)` and `Opus` name a model that `Claude Opus (Anthropic)` wrote with, `Claude Fable` doesn't), and look for words that name a self-check. That recognises common ways of naming models and sessions, not all of them, and a release may recognise more. So they are applied only at the gate, before the merge: `lint` never judges the words of a declaration that has landed again, and a release that recognises more never makes it fail on history it accepted (0.27.0). aisignoff can't verify who reviewed: `AI-Reviewed-by` is a declaration. `lint` of what has landed doesn't check tiers either, and whether a review was context-free stays with the people who declare it. The [gate](gate.md) checks the reviewer's tier before the merge, by the ranking of the repository and its organisation.

No level of generation requires an AI review by itself. A repository that wants one sets a [minimum](gate.md#minimum-levels). The [findings](#findings-f0-to-f3) are never a minimum: they are shown, and block nothing.

## How reports count an axis

[Reports](report.md) and badges count each axis on its own. An axis is *undeclared* when its level is missing or invalid, or when an error is about that axis (such as a missing name). An error about one axis leaves the other two as declared.
