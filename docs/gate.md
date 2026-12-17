# The gate

This page describes the gate: what it decides, and the format of its rules.

aisignoff has two layers, and keeping them apart is what keeps it stable:

- **The record**, `aisignoff lint` of the default branch. It trusts what has landed, and checks only the hard rules: valid levels, and the names each level needs. Its keys and rules are fixed, and the [1.0 contract](contract.md) freezes them. Nothing a repository configures can make it fail on history it accepted.
- **The gate**, the check before the merge: [`aisignoff check-pr`](pull-requests.md) on a pull request, with the lines and record files it adds. It decides what may land: which models may write a path, which reviews a path needs, at which levels. Its rules are a repository's and an organisation's to change at any time, and they change nothing that has landed.

So a stricter or looser rule, a new model or a model that slips a tier applies to the next pull request, never to history. A line keeps the levels it was accepted with.

The gate applies to history-mode declarations and reads the rules of the **proposal**, so a pull request that changes them is judged by the rules it would leave. A [static](files.md) proposal has no gate: the check uses the built-in rules.

**Who may change the rules** is for the repository to decide. A change of `.github/aisignoff-gate.toml` gives [Protection](protection.md) `1`, next to a Candidate result of its own. Require Protection on the host if only maintainers may change the gate. Without that, a pull request can lower its own requirements. Give the file a code owner, as `SIGNOFF.toml`.

**The rules must be usable:** valid TOML, only keys and kinds of rule this release knows, `version = 1`, a catch-all rule of each kind together with the organisation's default, and a ranking if a rule asks for a tier. Otherwise Candidate is `1` for every proposal that has the file, also for one that only adds a report. The message says whether the change leaves the broken rules or the target branch already has them. Those are for the maintainers of the gate to correct, and a pull request can do it.

**A default that can't be read stops the check** (exit code `2`): one that can't be reached (no network, an answer other than 404), and one that is read but not understood (a key or kind of rule this release doesn't know, a higher `version`). The way out is a newer aisignoff, a host and a token that can read the default, or `inherit = false` in the repository's file. One that isn't found while the file says `inherit = "required"` fails Candidate (`1`). An organisation therefore raises its default's format, or uses a new kind of rule, only once its repositories run a release that reads it; a repository that must not depend on that carries its own rules with `inherit = false` before it happens.

## The rules file

The gate reads two files:

- **The organisation's default**, `aisignoff/gate.toml` in the organisation's `.github` repository: the place where GitHub keeps defaults, like the pull request template. It's read through GitHub's API (with `gh` where it's on `PATH` and signed in, else, when `gh` is missing or fails, with `GH_TOKEN` or `GITHUB_TOKEN`) when the gate has something to judge; in a workflow, pass the job's token as `GH_TOKEN`, as the examples do, since GitHub limits unauthenticated reads sharply. A change there applies to every repository at its next pull request.
- **The repository's own**, `.github/aisignoff-gate.toml`. `check-pr` reads the one the proposal has. `aisignoff init` writes one: with the catch-all rules for `**` only when the organisation has no default, and else with them as comments, since a rule for `**` here comes after all of the default's rules and replaces them for every path. Its models replace the organisation's of the same name and version, if their vendors are equal or one gives none, and its rules come after the organisation's (the last matching rule counts). With `inherit = false`, the organisation's default isn't read. With `inherit = "required"`, it must be readable. With `true`, an answer of 404 counts as no default. A default that can't be reached for another reason (no network, an answer other than 404) stops the check; set `inherit = false` to check without it.

The organisation is the owner that the git remote names (`origin`, else the first remote). A remote URL that isn't valid, or an `http`, `https` or `ssh` URL without a host (`https:///o/r.git`), stops the check (exit code `2`), since it can't say whose default applies. A local path or a `file` URL names no organisation. On a host other than github.com, its default is read only through `gh` signed in to that host. An unsigned-in host is treated as having no default, as is a repository without a remote. A candidate that does not want inheritance may set `inherit = false`.

A gate file in the repository is the robust choice: `inherit = false`, or `true` with the organisation's rules as a base. It is read from the repository itself, wherever the check runs. The organisation's default depends on the hosting service: it is fetched from GitHub, with `gh` or a token. On another host its lookup needs a signed-in `gh` with `gh auth token --hostname`. A repository that must be checked the same way everywhere carries its rules and opts out of inheritance.

| Key | In | Value | Without it |
|---|---|---|---|
| `version` | the file | the integer `1` | required |
| `inherit` | the file | `true`, `false` or `"required"` | `true` |
| `name` | `[[model]]` | the model's name, as `Assisted-by` and `AI-Reviewed-by` give it | required |
| `vendor` | `[[model]]` | a string | the entry matches a name of any vendor; a name may leave out its vendor where only one entry matches |
| `version` | `[[model]]` | a string of numbers and dots: `"6"`, `"6.2"` | the entry matches any version |
| `tier` | `[[model]]` | an integer of `0` or more for every effort, or a table of efforts and such integers | required |
| `default-effort` | `[[model]]` | one of the efforts of `tier` | the smallest tier counts for a name without an effort |
| `path` | `[[develop]]`, `[[review]]` | a glob, or a list of globs | required |
| `min-tier` | `[[develop]]` | an integer; above `0` only with a ranking | `0` |
| `min-tier`, `tier-diff` | `[[review]]` | an integer, or a table of `A1`, `A2` and `A3` and integers (a level not given needs `0`); above `0` only with a ranking; `min-tier` `0` or more, `tier-diff` may be negative | `0` |
| `min-human` | `[[review]]` | `H0`–`H3` | no minimum |
| `min-ai` | `[[review]]` | `A0`–`A3` | no minimum |

Integers are TOML integers: `2.0` is refused. Keys are matched exactly, unlike the declaration keys of `SIGNOFF.toml`.

A file may have any number of `[[model]]`, `[[develop]]` and `[[review]]` tables, and no other key. So a rule with only a `path` asks for tier `0`, which every model of the ranking has, and lets each of them write (`[[develop]]`), or asks of an AI review only what `tier-diff = 0` asks: a reviewer of at least the writer's highest tier, and for A2 and A3 another model than the writers (`[[review]]`). With a ranking, a model that it doesn't have fails whatever the rule.

Together they must have a `[[develop]]` and a `[[review]]` rule for `path = "**"` (the glob written exactly so, alone or in a list of globs; `./**` or `**/*` don't count), so that every file has a rule. A file names a model once: two `[[model]]` entries of one file with the same name and version, and equal vendors or one without a vendor, are a configuration error (exit code `2`). `version` is the integer `1`; a higher number says that the file needs a newer aisignoff, and a key this release doesn't know is refused as a typo or a key of a newer one. Without any `[[model]]` in either file (a repository whose organisation has no default yet), nothing has a tier: the gate checks only the minimum levels of its rules, and compares model names by their words. A rule that asks for a tier then (`min-tier` or `tier-diff` above `0`, for any path or review level) would let every model pass while it reads as a minimum, so it is refused like any gate that can't be used: add the ranking, or leave the key out. Without either file, the gate checks what aisignoff always checked, and compares model names by their words.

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
version = "5"                              # degraded when 6 came out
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
min-tier = { A1 = 0, A2 = 2, A3 = 2 }   # as init suggests with a ranking: a capable model (A2, A3) is tier 2 or above
tier-diff = 0

[[review]]
path = "src/**"
min-tier = 2       # the reviewer's tier at least
tier-diff = 0      # and at least the writer's highest tier + tier-diff (1: one higher, -1: one lower)
min-human = "H1"   # minimum levels
min-ai = "A1"
```

## The ranking

One tier number describes a **model environment**: a model, its version and its tuning. Policies only compare tiers, so they don't need to know vendors' effort scales, which differ and aren't comparable.

- **`name`, `vendor`**: as the model is named in `Assisted-by` and `AI-Reviewed-by`.
- **`version`**: the digits given are fixed, the ones left out are open. `"6"` is every 6.x, `"6.2"` is 6.2 and 6.2.x only. The most specific entry that matches counts, and each version has one entry, so a newer model can push an older one down a tier: `Claude Opus` `"6"` at tier 2 and `"5"` at tier 1. An entry without `version` matches any version. Entries of the same version can differ in their vendor. A name without a vendor is then an error, since nothing says which entry it means.
- **`tier`**: an integer of `0` or more for every effort, or a table by effort in the vendor's words, in any case (`high` and `High` are one effort, so a table with both is refused). An effort that isn't listed may not be used at all.
- **`default-effort`** (optional): what a name without an effort counts as, one of the efforts of `tier`, for example the effort the tool uses unless told otherwise. Without it, the model's smallest tier counts.

The tiers are the organisation's to define: three, four or five levels, whatever separates the models it uses.

## Naming a model

`Assisted-by` and `AI-Reviewed-by` name a model as the ranking does, with its version, the vendor in brackets and the tuning in square brackets. How it reviewed comes after a comma in `AI-Reviewed-by`, and the report has [its own key](reviews.md#the-report-of-a-review); in `Assisted-by`, commas separate models, and the gate judges each of them as a writer:

```
Assisted-by: Claude Opus 6 (Anthropic) [effort=high]
AI-Reviewed-by: GPT Sol 6.2 (OpenAI) [effort=xhigh], new session without the generating conversation
```

A writer that the ranking doesn't know (`claude-opus-6`) is compared with the reviewer by its words, as without a ranking, so that a review by the same model isn't taken for one by another model. So is a landed writer whose name leaves open which vendor's entry it is. In a pull request template, a model box carries the same: `- [x] **Claude Opus 6** (Anthropic) [effort=high]`. Without an effort, the model's `default-effort` counts, or else its smallest tier.

The effort is a setting of the tool that runs the model, which an agent can read but not see in its context: Claude Code sets the environment variable `CLAUDE_EFFORT` for the commands it runs; Codex has it as `model_reasoning_effort` in its `config.toml` (in `$CODEX_HOME`, by default `~/.codex/`) or in the `-c model_reasoning_effort=...` it was started with; `AISIGNOFF_EFFORT` is the variable a workflow or a person sets for any tool. `aisignoff pr-body --model "Claude Opus 6"` prints the template with that model's box ticked and its effort filled in, from `--effort`, `AISIGNOFF_EFFORT` or `CLAUDE_EFFORT`, so an agent edits no Markdown by hand. The guides tell agents where to look. A model the ranking doesn't have, or an effort it doesn't allow, fails the gate.

`aisignoff template` writes aisignoff's pull request template with one box per model of the ranking, for the organisation's `.github` repository: `aisignoff template --out .github/PULL_REQUEST_TEMPLATE.md`.

## The rules

Rules have a `path`, a glob or a list of globs as in `SIGNOFF.toml`'s annotations, and the last rule that matches a file counts.

- **`[[develop]]`**: every model of `Assisted-by` of the lines of the path (G1–G3) must reach `min-tier`.
- **`[[review]]`**: an AI review of A1–A3 names at least one reviewer of the ranking, and one of them has at least `min-tier`, and of at least the highest tier among the models that wrote the content plus `tier-diff`; for A2 and A3, one and the same reviewer must be both of that tier and another model than the writers. Both are an integer, or a table by review level (`{ A1 = 0, A2 = 2, A3 = 2 }`, a level not given needs 0). This is what "a capable model" of A2 and A3 means for the path: aisignoff has no tiers of its own built in. An A2 or A3 also needs a reviewer that is another model of the ranking than the writers (another version of the same model doesn't count). `min-human` and `min-ai` are the minimum levels of the path.
- **What a change lands** is judged where it lands: each line (or unit) with the rules of its own path, so the last rule that matches a file counts for it, against what the change itself declares of it. Its human review is the description's, and its AI review is that of the change's own `self` entries that cover it (none: A0, [Reviews](reviews.md)); On each landing path, use the highest of the applicable `self` levels for `min-ai`. The description supplies the claims for `min-human` and the writers’ `min-tier`. Every new `self` entry also gets its own reviewer check against the description’s writers. Reviews that the record combines on the line from elsewhere (a whole-file review of the same content recorded earlier, a person's attestation in `SIGNOFF.toml`) don't count for the gate; they count in the record after the merge, which `report` shows. So a change that restores earlier content with H0 and no review fails `min-human` and `min-ai` like any other. Each `self` record's reviewer is judged on its own too, with the rules of the file it names. A file under `precedence = "override"`, which isn't resolved line by line, is checked with its path's rules against the description for generation and human review only: no reviewer tiers and no `min-ai`, whatever other files' `self` entries say. The override declares it A0 as a whole, so no review can meet a minimum on it.
- **The pull request's description** as a whole is held to the built-in rules (each level with the names it needs) whatever the change lands. For a change that needs a declaration, use the `**` rule on the description only when there are no landing lines or edited overrides. In that case there is no `min-ai` check. A change lands no line when it only deletes files or lines, or only changes files that need no declaration, or only changes whitespace in text under `ignore-whitespace` (the default): `min-ai` judges the lines a change adds.
- **SIGNOFF.toml.** An annotation that a pull request adds, edits, deletes or reorders is checked by the files it hands a new declaration (deleting one hands its files to another), on generation and human review: its AI review is A0, which `min-ai` doesn't ask of an annotation. A `[[commits]]` entry that a pull request adds is checked on the axes it sets, with the rules of every file whose lines its commit landed: correcting a commit's human review doesn't judge its writers, which are history.
- **A review pull request** records reviews of lines that have landed: the gate judges only the review (the reviewer's name and tier), for every entry it adds, also one that covers no line yet. The writers and the human review of those lines are history; a writer that the ranking knows still sets the tier the reviewer needs. The gate and `attest --commit` use each target file's current name for the path rule, with `**` when no target file remains.

## Minimum levels

A repository requires levels with the `[[review]]` rules, by path: `min-human` and `min-ai`.

```toml
# .github/aisignoff-gate.toml
[[review]]
path = "src/**"
min-human = "H1"   # a person ran the tests or reproduced the key results
min-ai = "A1"      # and a new AI session checked the change
```

- `min-human` takes H0–H3, `min-ai` takes A0–A3, for the files of the path.
- The rule of each file's path applies to the lines a change lands in it ([below](#what-the-gate-checks-and-when)); the rule for `**` applies to the description as a whole when there are no landing lines or edited overrides. `min-ai` asks a review of the lines a change adds: a change that lands none (it only deletes files or lines, or only changes whitespace in text under `ignore-whitespace`) meets it without a review. A file under `precedence = "override"` is exempt from `min-ai` and from the reviewer's tiers.

A later rule for a path can relax what `**` asks for that path, also for a change that only touches it:

```toml
[[develop]]
path = "**"
min-tier = 2       # code: a tier-2 model at least

[[develop]]
path = "docs/**"
min-tier = 0       # documentation: any model of the ranking
```

A change that only edits `docs/` passes with a tier-1 model; one that also edits `src/x.py` fails on the lines of `src/x.py`. Before 0.44, the description was held to the `**` rule as well, so a `docs/**` rule could only add to it.

The check before the merge fails a change below them; `lint` of what has landed doesn't. `SIGNOFF.toml` has no minimum levels.

## What the gate checks, and when

The gate judges declarations that are about to land:

- The description supplies generation and human review on each landing path and on edited overrides. The highest applicable `self` level for a path supplies its minimum AI review.
- Each new AI entry must meet the hard rules and qualify on its own. A `self` entry uses the description's writers. A later review uses each covered set of writers and the current path.
- Each new correction is judged on the axes it supplies and the paths it affects. Changed annotations are checked on their new G/H claims. New human attestations in `SIGNOFF.toml` follow the H hard rules. They neither face a path minimum nor supply the description's H.
- `annotate`, `attest` and `correct` give working preflights. They read the work tree's rules and give a note if the organisation's default can't be read. `check-pr` checks the committed proposal against the current target.

It also applies the checks that judge words: a self-check is no AI review, and without a ranking, model names are compared by their words. Everything else is the record's: once a change has landed, `lint` checks it by the hard rules only, and never with the gate's rules.

The agents' guides (`aisignoff guide --role dev` and `--role review`) list the gate's models, tiers and rules with their sources. They read the repository gate at the local tip of the default branch, or at the local commit named by `--base REV` (`--base HEAD` for the rules of a committed proposal). The organisation default comes from the owner named by the Git remote and is looked up when the guide runs. The briefing names the target commit and labels working-tree rules as a preview when no local default branch resolves or the target is ambiguous.

With `inherit = false` the guide skips the organisation gate lookup. A 404 for an optional default allows the available rules to apply. GitHub can also return 404 for a private file the token cannot read. A missing required default, or an unreachable or invalid default, leaves the guide's gate unresolved. Hosts other than GitHub.com need a signed-in `gh` to read an inherited default.

## Model tiers as a guideline

A guideline as of November 2026, with names only. A higher tier is a more capable model, as in the ranking; the gate's [ranking](#the-ranking) replaces it, by version and effort: a newer version of a name stays in its tier until the table changes. Each team decides what it counts as capable, places the models that aren't listed, and says so in its own rules.

| Tier | Claude (Anthropic) | ChatGPT (OpenAI) | Capable reviewer for |
|---|---|---|---|
| 4 | Fable, Mythos | Astra | everything |
| 3 | Opus | Sol | content written by tier 1 to 3, and G0 |
| 2 | Sonnet | Terra | content written by tier 1 or 2 |
| 1 | Haiku | Luna | content written by tier 1 |

The rows pair each vendor's lineup by position, its most capable model first, not by a benchmark. With several models in `Assisted-by`, the highest one counts.
