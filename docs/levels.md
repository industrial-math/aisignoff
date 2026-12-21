# Levels and findings

This page defines the levels: what each one means, and what a declaration of it needs. Read it before you declare a change or record a review. The level tables and the terms below are the definitions that the [1.0 contract](contract.md#41-levels-and-names) freezes; the examples in the tables and the advice on reports are guidance.

A repository or an organisation may ask for more, such as a minimum review for some paths or a capable model as reviewer, through its [gate](gate.md) or its own guidelines. It never changes what a level means.

## The three axes

A declaration gives one level on each axis, and the names behind it.

| Axis | Key | Levels | Names key |
|---|---|---|---|
| Generation | `AI-Generation` | **G0** Human · **G1** AI-assisted · **G2** AI-generated · **G3** AI-autonomous | `Assisted-by`: the AI tools and models that wrote it |
| Human review | `Human-Review` | **H0** Plausibility check · **H1** Tested · **H2** Reviewed line by line · **H3** Independently validated | `Reviewed-by`: the responsible person |
| AI review | `AI-Review` | **A0** No independent AI review · **A1** Context-free check · **A2** Check by a different model · **A3** Validated by a different model | `AI-Reviewed-by`: the reviewing model, and how |

- **Generation:** declare the highest level of any substantial part.
- **Reviews are cumulative:** a review level says that everything below it was done too. Declare the highest level completed.
- **Who declares what:** a pull request's description declares generation and human review. An AI review is recorded by the reviewer, in the review folder ([Reviews](reviews.md)).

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

The AI review axis counts only review that is independent of the session that wrote the content. Each level is the one below it plus one more kind of independence.

| Level | Meaning | Code | Research and writing |
|---|---|---|---|
| **A0** No independent AI review | Nothing, or only the generating session's own checks | The agent ran its own tests; or no AI looked at it | The session reread its own draft; or no AI looked at it |
| **A1** Context-free check | A new session, without the generating conversation, reviewed everything its record covers (the whole diff of each file it names, or the whole file) | Reads the full diff against the task; looks for bugs, missed cases and unclear code; runs the existing tests | Reads the full text; checks each step of the argument, that numbers agree between text, tables and figures, and that references exist |
| **A2** Check by a different model | A1, done by a different, capable model, which commits a review report | As A1, and the report | As A1, and the report |
| **A3** Validated by a different model | A2, and the reviewer produced new evidence and commits it with the report | Writes and runs new tests, edge cases or benchmarks, or compares with a reference implementation. The new tests and scripts are committed | Recomputes or derives the result another way, recreates plots with another method, proves it with a different ansatz, or searches for counterexamples. The scripts and derivations are committed |

The terms:

- **Context-free:** the reviewer gets the content and the task, not the generating conversation and not the author's conclusions. A subagent with a fresh context counts. A second model that reviews inside the generating conversation, with its context, doesn't: that is A0.
- **What it covers:** a review is of what its record covers, and of all of it:
    - a `self` entry, or an entry of a commit and a file: the whole diff of that file in that change;
    - an entry of a commit without a file: the whole diff of the commit;
    - an entry of a file's content: the whole file.

    A reviewer who read part of a change names the files it read, and each of those is reviewed at the level declared.

- **The AI review of a change as a whole** is the lowest, over the files in which the change lands a line or unit, of the highest `self` review of the file. A file without a `self` entry, a file under an [override](files.md#precedence-override), or a change that lands nothing gives A0. A pure rename, a change of the executable bit and a deletion land nothing; adding an empty file or emptying a file lands one unit. `check-pr` shows this level for a pull request, and `badge --commits` counts it for landed commits. It is a summary: it declares no line.
- **Different model:** a model that isn't named in `Assisted-by`. Another model of the same vendor counts (Fable reviewing Opus); another version of the same model doesn't. For G0 content, every model is a different one.
- **Capable:** what the `[[review]]` rules of the repository's [gate](gate.md) ask of the reviewer for the path, by the tiers of its ranking. The check before the merge enforces them; `lint` of what has landed doesn't judge capability. Without a ranking, the gate's model tiers are a guideline.

## The record of a review

What each level leaves behind:

- **A1:** its findings. No report is needed, but a report may be given.
- **A2:** its findings and one report, with the results. The report is committed with the record, or linked.
- **A3:** its findings, the report, and what the reviewer produced: the new tests, benchmarks, scripts or derivations, committed with it.

A1 gives findings too, so that a context-free check by the model that wrote the content is a reference for what a different model finds at A2 and A3.

**The reviewer only reviews.** It reports what it found and changes nothing in the content it reviews. A reviewer that fixes what it found has written part of the content: it is no longer independent of it, and the next review would need yet another model. The fixes are the author's, in the same change or a later one, and a later review checks them.

**The report** is the repository's or its organisation's business: aisignoff never reads it. [`examples/review-report.md`](https://github.com/industrial-math/aisignoff/blob/main/examples/review-report.md) is a template to start from. Whatever its form, a report should keep two things apart:

- **Findings in this change:** what the change itself introduces or makes worse, each with its [severity](#severity).
- **Outside this change:** problems the reviewer met that were there before, each with the reason why the change isn't their cause. They don't count towards the findings of the record. A maintainer reads this part to see that it really is separate.

The record names the review's report and its most severe finding; the report names the lines. [Reviews](reviews.md) says where a record goes and what it covers, and [Record a review](record-a-review.md) has the steps.

## Severity

`AI-Review-Findings` gives the most severe finding in what the entry covers, or `none`.

| Severity | Meaning | Code | Research and writing |
|---|---|---|---|
| **critical** | The work fails its purpose, or does harm | Data loss or corruption, a security hole, a crash or wrong results in the main use case | A central result or conclusion is wrong; a proof fails; data are misused |
| **major** | A wrong result or behaviour in a case that matters, with no easy way around it | A wrong result for a supported input; a broken feature; a missing check that lets invalid input through | A wrong number, formula or figure that a reader would rely on; a gap in an argument; a reference that doesn't say what is claimed |
| **minor** | A limited effect, or an easy way around it | A wrong result in a rare edge case; a misleading error message; a missing test | An imprecise statement; an inconsistency between text and table that doesn't change a result |
| **trivial** | No effect on results or behaviour | Naming, style, comments, typos | Wording, layout, typos |

The four levels follow the severity of IEEE Std 1044-2009, the standard classification for software anomalies (critical, major, minor, inconsequential; its "blocking" counts as critical here), and of bug trackers such as Bugzilla. A security finding takes its level from its [CVSS](https://www.first.org/cvss/) rating: critical and high are critical, medium is major, low is minor.

A finding is recorded, not a threshold: a change with a major finding can be merged, and its lines show the finding until a later review finds it fixed. Whether a finding was rated correctly, and whether it really lies outside the change, stays with the people who declare it.

## Findings: F0 to F3

Reports show a fourth axis next to the three that are declared: what the independent AI reviews of a line left open. No one declares it; it follows from the `AI-Review-Findings` of the recorded reviews.

| Level | Meaning |
|---|---|
| **F-** Not reviewed | No valid A1–A3 review with findings covers the line. Reviews reset by [starting fresh](reviews.md#starting-fresh) don't count |
| **F0** Reviewed, nothing open | The last review of the deepest level that gave findings, and every review after it, found nothing, or only trivial findings |
| **F1** Minor finding open | The worst finding since that review is minor |
| **F2** Major finding open | The worst finding since that review is major |
| **F3** Critical finding open | The worst finding since that review is critical |

How a line gets its findings:

- **A review sets the lines it covers.** An A1–A3 entry gives its findings to the lines it covers. A review may give each file its own findings.
- **A changed line starts at F-.** The commit that changed it is its new owner, and no review of it has been recorded yet. An exact restoration of content that a review covered can be covered again ([How reviews combine](reviews.md#how-reviews-combine)).
- **The deepest review anchors the findings.** The *anchor* is the last commit that recorded one of the deepest reviews that gave findings. The line shows the most severe finding of every review that the anchor or a later commit recorded. So a review clears a finding only when it is at least as deep as the anchor, and any later review can raise it ([How reviews combine](reviews.md#how-reviews-combine)).
- **A review without findings** counts for the AI review level and the names, and leaves the findings as they were.

F- (unreviewed) and F2 or F3 (a known open problem) need attention: the [interactive report](report.md) shows both as figures at the top. The findings reach as far as the record does: a file of a commit is the finest unit, since aisignoff never reads the report that names the lines.

## What a valid declaration needs

`lint` applies these rules to every declaration, before and after the merge; the report is checked only for an entry that a pull request adds:

| Key | Needed |
|---|---|
| `AI-Generation`, `Human-Review`, `AI-Review` | always. With `[history]`, `AI-Review` comes only from the record files of the review folder: a commit message, a description or an annotation gives A0 |
| `Reviewed-by` | always: every level of human review has a responsible person |
| `Assisted-by` | for G1–G3; not allowed with G0 |
| `AI-Reviewed-by` | for A1–A3; not allowed with A0 |
| `AI-Review-Report` | for a new A2 or A3 record entry; optional for A1 |

A needed name counts only if it has a letter or a digit: `Reviewed-by: ---` names nobody. Which characters are letters and digits follows the Unicode version of the Python that runs aisignoff ([contract 2.4](contract.md#s2-4)), so a name in a script that only a newer Unicode has counts under a newer Python only.

Before the merge, the check of a pull request also judges the words of what the change declares:

- **An AI review names a model that reviewed.** A1–A3 whose `AI-Reviewed-by` names no model, such as a vendor alone (`Anthropic`), fails.
- **A self-check is A0.** A1–A3 whose `AI-Reviewed-by` names only a self-check, the same session or the generating session, fails.
- **A2 and A3 need a different model.** A2 or A3 whose `AI-Reviewed-by` names only models of `Assisted-by` fails. A new session of a model that wrote the content is A1. For a change, `Assisted-by` is its description's, and `AI-Reviewed-by` that of its `self` records.

These checks compare model names by their words, without vendors, providers, tools and the effort: `Claude Opus 5.5 (Amazon Bedrock)`, `Cursor (Claude Opus)` and `Opus` name a model that `Claude Opus (Anthropic)` wrote with; `Claude Fable` doesn't. They recognise common ways of naming models and sessions, not all of them, and a release may recognise more. So they apply only before the merge: `lint` never judges the words of a landed declaration again. The [gate](gate.md) adds the checks of its ranking: which models may write a path, and which reviewers it needs.

No level of generation requires an AI review by itself. A repository that wants one sets a minimum in its [gate](gate.md). The findings are never a minimum: they are shown, and block nothing.

## How reports count an axis

[Reports](report.md) and badges count each axis on its own. An axis is *undeclared* when its level is missing or invalid, or when an error is about that axis, such as a missing name. An error about one axis leaves the other two as declared.
