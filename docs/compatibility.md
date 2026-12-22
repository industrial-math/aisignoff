# Compatibility

This page is for anyone who pins AIsignoff in a workflow or a pre-commit hook, or reads its output in a script. It says what a 1.x release keeps, so that you know what raising the pin can change. The exact terms are in the [1.0 contract](contract.md); where the two differ, the contract counts.

AIsignoff is at 0.68.0. From 1.0.0 on, it follows [semantic versioning](https://semver.org): new features come in a minor release (1.1.0), a patch release (1.0.1) has fixes and changes of what the contract doesn't cover, and a breaking change waits for 2.0.0.

## What 1.x keeps

A 1.x release doesn't change a *stable observation* on a *supported input* ([contract 1.2](contract.md#s1-2)). A supported input is a repository, file, option or environment that meets the contract, and what a rule of the contract defines as invalid. What a release refuses only because it doesn't know it (a command, an option, a key) may get a meaning in a minor release. The stable observations are:

- the exit status of each command, and the two statuses of `check-pr`;
- the levels, names and findings of each line, file and change;
- which setting, record, description, file or line is in error, not the words that say so;
- the documented keys of the JSON output with their meaning, the badge files, and the names the contract calls stable;
- what the entries that commands write and delete mean.

This covers:

- **The levels.** The axes `AI-Generation`, `Human-Review` and `AI-Review`, the levels G0 to G3, H0 to H3 and A0 to A3, the findings values, and what they mean ([Levels and findings](levels.md)).
- **The declarations.** The names keys, the grammar of commit messages and pull request descriptions, the template's boxes, and the rules that decide which declaration a line takes ([How a line gets its levels](history.md)). A line keeps its levels when you upgrade, unless a release [fixes](#fixes) a wrong result.
- **[`SIGNOFF.toml`](signoff-toml.md),** format `version = 4`. A file that is valid under 1.0 stays valid and means the same. An unknown key is a configuration error. A key that a 1.x release adds is one a repository opts into, with `requires-aisignoff`: an older release then names the release it needs.
- **The record files** of the review folder, format `version = 1`. They are add-only and stay readable beyond 1.x, with their targets, levels and findings; a major release that resolves them differently documents it as a migration.
- **[Commands](commands.md):** the commands, their options, their defaults and the exit codes. New commands, options and values may come in a minor release; a command line that worked keeps working as before, and every command keeps to the exit codes `0`, `1`, `2`, `3` and `130`. Options are given by their full names, so a new option can't make an abbreviation ambiguous.
- **The JSON output** of `report` and `diff`, `"format": 1`, with [its keys](report.md#json-output). A new key may come in a minor release, in an object with named keys (not in one keyed by levels or axes): ignore keys you don't know, and check `format`. The order of an array is covered only where the reference gives it. Removing a key or changing its meaning raises `format`, in 2.0 only. Of `check-pr`'s JSON, only the [verdicts, the applicability and the identity of the comparison](commands.md#stable-keys) are stable.
- **The badge files:** their names and the [shields.io endpoint](https://shields.io/badges/endpoint-badge) schema.
- **The gate file,** format 1: its syntax and how its rules judge a declaration ([The gate](gate.md)). Its policy is not covered (below).
- **The [conformance corpus](contract.md#3-fixes-that-change-levels)** (`tests/conformance/`): small histories with the levels each line must get. Every 1.x release gives their results.
- **Names other tools rely on:** the blame cache's folder `.git/aisignoff/`, the guide's roles and markers, the skill folders, the pre-commit hook id `aisignoff-lint`, and the environment variables that [contract 8](contract.md#8-environment) marks stable.

What AIsignoff can't express, and where it is best effort, is on [Known limitations](limitations.md).

## Fixes

A minor or patch release may correct a result that contradicts the contract, or decide a case that the contract or the [known limitations](limitations.md) of 1.0.0 leave open. It never changes a result that they decide correctly. Where they say nothing, the behaviour of 1.0.0 counts for landed declarations and documented inputs, not for internal errors, combinations of options the reference doesn't give, or presentation. The changelog lists such a fix under **Levels** if it changes levels, names, findings or whether plain `lint` passes, else under **Fixed** ([contract 3](contract.md#3-fixes-that-change-levels)).

Every line is worked out from the whole history on each run, so a fix changes the levels of existing lines when you upgrade. Pin an exact version in CI (`aisignoff==1.2.3`), raise it on purpose, and read the **Levels** entries of the [changelog](changelog.md) first. AIsignoff never changes a result because a newer release exists.

## Deprecations

Before 2.0 removes or changes something stable, a 1.x release deprecates it. The docs and the changelog name the replacement, or say that there is none, and AIsignoff shows a note where it can see the use. A note never fails `--strict`. 2.0.0 doesn't remove or change it earlier than three months after the release that deprecated it ([contract 1.3](contract.md#s1-3)). A deprecated feature keeps working until 2.0.

## What may change in any release

[Contract 10](contract.md#10-not-covered) has the full list. The main points:

- **Text for people:** messages, the text and Markdown of `report` and `diff`, and the free text in JSON output. Parse `--json` instead.
- **The [HTML folder report](report.md#the-interactive-report):** its look and colours.
- **Warnings.** A minor release may add a warning, so `--strict` of `lint` and of `check-pr` can fail where it passed; a patch release adds none. Plain `lint` doesn't fail on a warning. A message solely about the words of a landed commit is a note, never a warning, such as an ignore-revs entry that names a commit which declares levels. A warning about something you can change without rewriting history, such as an ignore-revs entry that names a merge, can fail `--strict`.
- **The gate's policy:** the models of a ranking and their tiers, how model names and self-checks are recognised, and how the organisation's default is found. So the check of a new pull request can become stricter. `lint` of history never reads the gate.
- **The diagnostics of `check-pr`:** every key of its JSON that isn't [stable](commands.md#stable-keys).
- **Host lookups:** how the default branch, the owner's template and the CI's pin are found, and what `pr-body` and `template` print.
- **The badges' text and colours,** except the suffix ` (static)` of static mode.
- **The layout of written files,** and the names `attest` gives new record files.
- **The guides' text,** the files of the blame cache, and how AIsignoff calls git.
- **The Python modules** of the package: importing AIsignoff isn't supported.
- **The examples** in `examples/`, and the organisation's reusable workflows.
- **The environment.** AIsignoff supports Linux, the CPython versions from 3.11 on that aren't past their end of life when a minor release comes out (its patch releases may add a newer one), and git 2.34 or later. A minor release may drop a Python past its end of life, or raise the lowest git once an earlier minor release has announced it and the Ubuntu LTS release that set the old one (22.04 for 2.34) has left Canonical's standard support ([contract 8](contract.md#8-environment)).

git's line diff can change between git releases, and with it the owner of a line next to an edit. That is a change of git, not of AIsignoff: pin git in CI where it matters. The same goes for Python: the TOML it reads and which characters count as letters in a name follow its version.

## Versions

The release candidates `1.0.0rc1` to `1.0.0rc10` came between 0.14.0 and 0.15.0 and are yanked on PyPI. 0.15.0 and later have everything they had. A workflow that still pins a release candidate pins an exact release instead. A range such as `>=1.0.0rc6` includes no 0.x release, and takes 1.0.0 as soon as it is published.

A `SIGNOFF.toml` of an earlier format (`version` 1 to 3) is no longer read: [Upgrading](migrating.md) says how to convert it. The [changelog](changelog.md) lists what changed in each release.
