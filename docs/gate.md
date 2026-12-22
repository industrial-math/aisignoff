# The gate

This page is for maintainers who decide which models may write a repository's code and which reviews it needs. At the end you have a gate file with a ranking of models and rules by path, and you know which of its rules the check before the merge applies.

## What the gate decides

AIsignoff checks in two places, and keeps them apart:

- **The record** is `aisignoff lint` of what has landed. It checks only the hard rules: valid levels, and the names each level needs. The [contract](contract.md) fixes them, and nothing a repository configures can make `lint` fail on history it accepted.
- **The gate** is the check before the merge, [`aisignoff check-pr`](pull-requests.md). It decides what may land: which models may write a path, which reviews a path needs, and at which levels.

A stricter or looser rule, a new model or a model that drops a tier applies to the next pull request, never to history. A line keeps the levels it was accepted with.

The gate applies to repositories with `[history]`. It reads the rules of the **proposal**, so a pull request that changes them is judged by the rules it would leave. A proposal without `[history]` (a [static](files.md) one) has no gate: the check applies the built-in rules only.

## Set it up

1. **Decide where the rules live.** An organisation keeps its default in its `.github` repository, as `aisignoff/gate.toml`. A repository adds or replaces rules in `.github/aisignoff-gate.toml`. `aisignoff init` writes the repository's file.
2. **Rank the models** you allow, by version and effort ([The ranking](#the-ranking)). The [tiers below](#model-tiers-as-a-guideline) are a starting point.
3. **Write the rules by path:** who may write (`[[develop]]`) and what a review needs (`[[review]]`), with a catch-all rule for `**` of each kind ([The rules](#the-rules)).
4. **Protect the file.** Require [Protection](protection.md) on the host, or give the file a code owner, if only maintainers may change the gate. Otherwise a pull request can lower its own requirements.
5. **Check it.** `aisignoff guide --role dev` lists the effective models and rules with the file each comes from.
6. **Give the models a box** in the pull request template: `aisignoff template` writes one from the ranking ([Work with AI agents](agents.md)).

## The rules file

The gate reads two files:

- **The organisation's default**, `aisignoff/gate.toml` in the organisation's `.github` repository, where GitHub keeps defaults such as the pull request template. A change there applies to every repository at its next pull request.
- **The repository's own**, `.github/aisignoff-gate.toml`. The check reads the one committed in the proposal. Its `[[model]]` entries replace the organisation's of the same name and version, if their vendors are equal or one of them gives none. Its rules come after the organisation's, and the last rule that matches a file counts.

`inherit` in the repository's file says whether the organisation's default is read:

| `inherit` | The organisation's default |
|---|---|
| `true` (the default) | read if there is one. GitHub's answer 404 counts as none |
| `"required"` | must be read: without it, Candidate fails (`1`) |
| `false` | not read: the repository's rules alone apply |

**Where the default comes from.** The organisation is the owner that the git remote names (`origin`, else the first remote). A remote without an owner, such as a local path or a `file` URL, and a repository without a remote, have no default. A remote URL that isn't valid, or an `http`, `https` or `ssh` URL without a host, stops the check (exit code `2`): it can't say whose default applies. The default is read through GitHub's API: with `gh` where it is on `PATH` and signed in, else with `GH_TOKEN` or `GITHUB_TOKEN`. In a workflow, pass the job's token as `GH_TOKEN`, since GitHub limits unauthenticated reads sharply. On a host other than github.com, the default is read only through `gh` signed in to that host; without it, the host counts as having no default.

**When `init` writes the file,** it writes the catch-all rules for `**` only when the organisation has no default, and as comments otherwise: a rule for `**` in the repository's file comes after all the default's rules and replaces them for every path.

A file of the repository with `inherit = false` is checked the same way wherever the check runs. A repository that must not depend on the host or the network carries its own rules that way.

### Keys

| Key | In | Value | Without it |
|---|---|---|---|
| `version` | the file | the integer `1` | required |
| `inherit` | the file | `true`, `false` or `"required"` | `true` |
| `name` | `[[model]]` | the model's name, as `Assisted-by` and `AI-Reviewed-by` give it | required |
| `vendor` | `[[model]]` | a string | the entry matches a name of any vendor; a name may leave out its vendor where only one entry matches |
| `version` | `[[model]]` | a string of numbers and dots: `"6"`, `"6.2"` | the entry matches any version |
| `tier` | `[[model]]` | an integer of `0` or more for every effort, or a table of efforts and such integers | required |
| `default-effort` | `[[model]]` | one of the efforts of `tier` | the lowest tier counts for a name without an effort |
| `path` | `[[develop]]`, `[[review]]` | a glob, or a list of globs | required |
| `min-tier` | `[[develop]]` | an integer of `0` or more; above `0` only with a ranking | `0` |
| `min-tier`, `tier-diff` | `[[review]]` | an integer, or a table of `A1`, `A2` and `A3` and integers (a level not given needs `0`); above `0` only with a ranking. `min-tier` is `0` or more, `tier-diff` may be negative | `0` |
| `min-human` | `[[review]]` | `H0`–`H3` | no minimum |
| `min-ai` | `[[review]]` | `A0`–`A3` | no minimum |

- **Numbers** are TOML integers: `2.0` and `"2"` are refused.
- **Keys** are matched exactly, unlike the declaration keys of `SIGNOFF.toml`. A key this release doesn't know is refused, as a typo or a key of a newer release.
- **Tables:** any number of `[[model]]`, `[[develop]]` and `[[review]]` tables, and no other key.
- **The catch-all.** Together, the two files need a `[[develop]]` and a `[[review]]` rule whose `path` is exactly `**`, alone or in a list (`./**` or `**/*` don't count), so that every file has a rule.
- **One entry per model.** Two `[[model]]` entries of one file with the same name and version, and equal vendors or one without a vendor, make the file unusable: Candidate `1` for the repository's file, exit code `2` for the inherited default ([When the rules can't be used](#when-the-rules-cant-be-used)).
- **A tier needs a ranking.** Without any `[[model]]` in either file, nothing has a tier. A rule that asks for one (`min-tier` or `tier-diff` above `0`, for any path or review level) would let every model pass while it reads as a minimum, so the file is refused as unusable. Without a ranking, the gate checks only the minimum levels, and compares model names by their words.
- **Without either file,** the gate applies the built-in rules only.

```toml
version = 1
inherit = true

# The ranking: the model environments that may be used, and their tier
[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "6"                              # 6, 6.1, 6.2.3, ...
tier = { medium = 2, high = 3, max = 3 }   # by effort; efforts not listed may not be used

[[model]]
name = "Claude Opus"
vendor = "Anthropic"
version = "5"                              # one tier lower now that 6 is out
tier = { high = 1, max = 2 }

[[model]]
name = "GPT Sol"
vendor = "OpenAI"
version = "6.2"                            # 6.2 and 6.2.x only, not 6.1 or 6.3
tier = { medium = 2, high = 2, xhigh = 3 }

# Who may write a path: every model of Assisted-by needs the tier
[[develop]]
path = "**"
min-tier = 0

[[develop]]
path = "src/**"
min-tier = 2

# What a review of a path needs
[[review]]
path = "**"
min-tier = { A1 = 0, A2 = 2, A3 = 2 }   # a capable reviewer for A2 and A3: tier 2 or above
tier-diff = 0

[[review]]
path = "src/**"
min-tier = 2       # the reviewer's tier at least
tier-diff = 0      # and at least the writer's highest tier + tier-diff (1: one higher, -1: one lower)
min-human = "H1"   # minimum levels
min-ai = "A1"
```

## The ranking

A tier number describes a **model environment**: a model, its version and its effort. Rules only compare tiers, so they don't depend on vendors' effort scales, which differ and can't be compared.

- **`name`, `vendor`**: as the model is named in `Assisted-by` and `AI-Reviewed-by`.
- **`version`**: the digits given are fixed, the ones left out are open. `"6"` is every 6.x, `"6.2"` is 6.2 and 6.2.x only. The most specific entry that matches counts, and each version has one entry, so a newer model can push an older one down a tier: `Claude Opus` `"6"` at tier 2 and `"5"` at tier 1. An entry without `version` matches any version.
- **Vendors.** Entries of the same name and version can differ in their vendor. A name without a vendor that matches several equally specific entries of different vendors is an error, since nothing says which one it means.
- **`tier`**: an integer of `0` or more for every effort, or a table by effort in the vendor's words. Efforts are compared without regard to case, so a table with both `high` and `High` is refused. An effort that isn't listed may not be used.
- **`default-effort`** (optional): what a name without an effort counts as, one of the efforts of `tier`, such as the effort the tool uses unless told otherwise. Without it, the model's lowest tier counts.

With a ranking, a writer or reviewer that it doesn't have fails, whatever the rule. That holds for every name of `AI-Reviewed-by` that counts as a reviewer (every one that isn't a self-check): each must be a model of the ranking with an effort it allows, also where another name of the entry already meets the rule. The tiers are the organisation's to define: three, four or five levels, whatever separates the models it uses.

## Naming a model

`Assisted-by` and `AI-Reviewed-by` name a model as the ranking does: the name with its version, the vendor in parentheses and the effort in square brackets. In `AI-Reviewed-by`, how it reviewed may follow after a comma; the report has its own key, `AI-Review-Report` ([Declaration keys](signoff-toml.md#declaration-keys)). In `Assisted-by`, commas separate models, and the gate judges each of them as a writer.

```text
Assisted-by: Claude Opus 6 (Anthropic) [effort=high]
AI-Reviewed-by: GPT Sol 6.2 (OpenAI) [effort=xhigh], new session without the generating conversation
```

In a pull request template, a model box carries the same: `- [x] **Claude Opus 6** (Anthropic) [effort=high]`. Without an effort, the model's `default-effort` counts, or else its lowest tier. A model the ranking doesn't have, or an effort it doesn't list, fails the gate. [Work with AI agents](agents.md#name-the-model) says where an agent finds its effort.

A writer that the ranking doesn't know (such as `claude-opus-6`) is compared with the reviewer by its words, as without a ranking, so that a review by the same model isn't taken for a review by another model. So is a landed writer whose name leaves open which vendor's entry it is.

## The rules

A rule has a `path`: a glob or a list of globs, matched as the globs of `SIGNOFF.toml` ([Annotations](signoff-toml.md#annotations)). The last rule of a kind that matches a file counts for it.

- **`[[develop]]`**: every model of `Assisted-by` (G1–G3) must reach `min-tier`.
- **`[[review]]`**: each new AI review of A1–A3 names at least one reviewer, every reviewer it names is in the ranking (above), and at least one of them has a tier of at least `min-tier` and at least the highest tier among the models that wrote the content plus `tier-diff`. For A2 and A3, that same reviewer must also be another model than the writers: another version of the same model doesn't count. This is what "a capable model" means for a path: AIsignoff has no tiers of its own. `min-human` and `min-ai` are the minimum levels of the path ([Minimum levels](#minimum-levels)).

**What a change lands** is judged where it lands: each line, or unit of a file that has no lines, by the rules of its own path.

- **Writers and human review** come from the description: its `Assisted-by` against `[[develop]]`, its human review against `min-human`.
- **The AI review** of a path, for `min-ai`, is the highest level among the change's own `self` entries for it, or A0 without one ([Record a review](record-a-review.md)). Reviews that the record combines on a line from elsewhere, such as a review of the same content recorded earlier or a person's attestation in `SIGNOFF.toml`, don't count for the gate. They count in the record after the merge, which `report` shows. So a change that restores earlier content with H0 and no review fails `min-human` and `min-ai` like any other.
- **Each new `self` entry** is judged on its own against the description's writers, with the rules of the file it names.
- **A file under `precedence = "override"`** isn't resolved line by line. It is checked against the description for generation and human review only: no reviewer tiers and no `min-ai`. The override holds it at A0 as a whole, so no review could meet a minimum on it.
- **A change that lands no line** only deletes files or lines, only changes files that need no declaration, or only changes whitespace in text under `ignore-whitespace` (the default). If it edits no override either, its description is judged by the rules for `**`, on generation and human review, without `min-ai`.

**The description as a whole** is always held to the built-in rules: each level with the names it needs.

**`SIGNOFF.toml`.** An annotation that a pull request adds, edits, deletes or reorders is checked by the files it declares differently afterwards (deleting one hands its files to another), on generation and human review: an annotation's AI review is A0, which `min-ai` doesn't ask of it. A new `[[commits]]` entry is checked on the axes it sets, with the rules of every file whose lines its commit landed: correcting a commit's human review doesn't judge its writers, which are history. A person's new `[[attestations]]` entry follows the hard rules of human review; it isn't held to a path's minimum and doesn't count towards the description's human review.

**A review pull request** records reviews of lines that have landed. The gate judges only the reviews: the reviewer's name and tier, for every entry it adds, also one that covers no line yet. The writers and human review of those lines are history, but a landed writer that the ranking knows still sets the tier its reviewer needs. The path rule is that of each reviewed file's current name, or of `**` when no file remains.

**Words.** The gate also applies the checks that judge words, with or without a ranking: a reviewer named only as a self-check is no AI review, and A2 and A3 need another model than the writers. They are best effort ([contract 4.1](contract.md#41-levels-and-names)).

`annotate`, `attest` and `correct` apply the same rules as an estimate, from the working tree's gate file. `check-pr` applies them to the committed proposal.

## Minimum levels

A repository requires levels by path, with `min-human` and `min-ai` in `[[review]]` rules:

```toml
# .github/aisignoff-gate.toml
[[review]]
path = "src/**"
min-human = "H1"   # a person ran the tests or reproduced the key results
min-ai = "A1"      # and a new AI session checked the change
```

- `min-human` takes H0–H3 and `min-ai` A0–A3, for the files of the path.
- A change below them fails the check before the merge. `lint` of what has landed doesn't apply them, and `SIGNOFF.toml` has no minimum levels.
- `min-ai` asks a review of the lines a change lands. A change that lands none meets it without a review, and a file under an override is exempt ([The rules](#the-rules)).

A later rule for a path can relax what `**` asks, also for a change that only touches that path:

```toml
[[develop]]
path = "**"
min-tier = 2       # code: a tier-2 model at least

[[develop]]
path = "docs/**"
min-tier = 0       # documentation: any model of the ranking
```

A change that only edits `docs/` passes with a tier-1 model; one that also edits `src/x.py` fails on the lines of `src/x.py`.

## Who may change the rules

The rules a proposal brings are the ones it is judged by, so a pull request that loosens them is judged by the looser rules. A change of `.github/aisignoff-gate.toml` gives [Protection](protection.md) `1`, next to Candidate's own result. Require Protection on the host if only maintainers may change the gate, and give the file a code owner, as `SIGNOFF.toml`.

## When the rules can't be used

Whose file it is decides the result:

- **The repository's file: Candidate `1`.** The file isn't valid TOML or is invalid (two entries for one model included), has a key or kind of rule this release doesn't know, has a `version` other than `1`, leaves no catch-all rules together with the default, asks for a tier without a ranking, or says `inherit = "required"` and the default isn't found. Every proposal that has the file fails, also one that only adds a review. The message says whether the change brings the broken file or the target already has it. A pull request can repair it.
- **The inherited default: exit code `2`.** It can't be reached (no network, an answer other than 404), or it is read and can't be used: a key or kind of rule this release doesn't know, a higher `version`. This stops the check of every proposal that inherits it. The way out is a newer AIsignoff, a host and token that can read the default, or `inherit = false` in the repository's file.
- **No default: no failure.** GitHub answers 404 and the file doesn't say `inherit = "required"`. GitHub gives the same answer to a token that may not read the default.

A minor release may add a kind of rule, a key or a value ([contract 6.7](contract.md#67-the-gate-file-format-1)); a file opts in by using it, and a release that doesn't know it can't use the file. So an organisation raises its default's `version`, or uses an addition, only once its repositories run a release that reads it: otherwise every repository that inherits the default and runs an older release stops, whether or not it changed. A repository that must not depend on that carries its own rules with `inherit = false` before it happens.

## What the guide shows

`aisignoff guide --role dev` and `--role review` list the effective models, tiers and rules with their sources. They read the repository's gate file at the target branch's local tip, or at the commit given with `--base` (`--base HEAD` for the rules of a committed proposal), and look up the organisation's default when they run. Where no local default branch resolves, or the target is ambiguous, the guide shows the working tree's rules and labels them as a preview. With `inherit = false` it doesn't look up the default. A required default that is missing, or a default that can't be reached or used, leaves the guide's gate unresolved.

## Model tiers as a guideline

A guideline as of November 2026, by model family. A higher tier is a more capable model, as in the ranking. A gate's [ranking](#the-ranking) replaces it, by version and effort. Each team decides what it counts as capable, places the models not listed, and writes that into its own rules.

| Tier | Claude (Anthropic) | ChatGPT (OpenAI) | Capable reviewer for |
|---|---|---|---|
| 4 | Fable, Mythos | Astra | everything |
| 3 | Opus | Sol | content written by tier 1 to 3, and G0 |
| 2 | Sonnet | Terra | content written by tier 1 or 2 |
| 1 | Haiku | Luna | content written by tier 1 |

The rows pair each vendor's models by their position in its lineup, the most capable first, not by a benchmark. With several models in `Assisted-by`, the highest one counts.
