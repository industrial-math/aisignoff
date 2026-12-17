# Compatibility

aisignoff is at 0.66.0. While the format still changes, it stays below 1.0: a 0.x release may change what this page lists, with a **Breaking** note in the [changelog](changelog.md), so pin an exact version in a workflow or a pre-commit hook. From 1.0.0 on, it follows [semantic versioning](https://semver.org), and this page lists what that covers. The exact terms are in the draft of the [1.0 contract](contract.md).

## What 1.x will keep stable

A minor or patch release (1.1, 1.0.1, …) won't change a *stable observation* on a *supported input*; that will need 2.0. The [contract](contract.md#s1-2) defines both. In short, a repository, a file, an option and an environment that meet the contract are supported, and so is what it says is refused. These are stable:

- the exit status of each command, and the two statuses of `check-pr`;
- the levels, names and findings of each line, file and change;
- what is in error, not the words that say so;
- the documented keys of the JSON output with their meaning, and the badge files. The key `aisignoff` holds the version that wrote the output, so its value differs.

Additions that a reader must ignore or that a repository opts into are compatible, and come in a minor release. Fixes follow the rules [below](#fixes), and [some things](#what-may-change-in-any-release) may change in any release.

This covers:

- **The levels.** The three axes, their names (`AI-Generation`, `Human-Review`, `AI-Review`), the levels G0–G3, H0–H3 and A0–A3 and their meaning.
- **The names.** `Assisted-by`, `Reviewed-by` and `AI-Reviewed-by`, and the lines `AI-Review-Findings` and `AI-Review-Report`.
- **The record, and the gate's file format.** `lint` of what has landed, with its fixed keys and hard rules, is what 1.x keeps. The [gate](gate.md), the check before the merge with the rules a repository and its organisation configure, keeps its commands, and the syntax and evaluation of its file format 1 as its rules file, ranking and rules are described now. New kinds of rules may be added, and its policy may change in any release: the models of a ranking and their tiers, how model names and self-checks are recognised, how the organisation's default is found. It never applies to what has landed.
- **[`SIGNOFF.toml`](signoff-toml.md)**, format `version = 4`. A file that is valid today stays valid and keeps its meaning. Every key must be understood: an unknown key is a configuration error, never ignored. Should a later release add a key, a repository that uses it sets `requires-aisignoff`, and an older release says which release it needs.
- **[Line-level](history.md) declarations**: commit trailers, the pull request template's checkboxes, `[[commits]]` and `[[attestations]]`, and the rules that decide which declaration a line takes. A line keeps its levels when you upgrade, unless a release [fixes](#fixes) a wrong result. Every line is worked out from the whole history on each run, so pin the version your CI uses and raise it on purpose. The levels don't depend on the git configuration of the user or the machine (aisignoff runs git without it, pins the settings that would change them, and ignores text conversion and replace refs), but git's line diff can change between git releases, so a container image with a fixed git keeps them exactly. The checks that judge words (a self-check, a different model) apply only to new declarations, before the merge, so a release that recognises more never fails history. What the line model can't express, and what is best effort, is on the page [Known limitations](limitations.md).
- **The [conformance corpus](contract.md#3-fixes-that-change-levels)** (`tests/conformance/`): small histories with the levels each line must get. Every 1.x release gives their results. New cases may be added, and a manifest of their hashes shows any change of an existing one. The contract says what a case asserts and how to claim that an implementation passes.
- **[Commands](commands.md)**: the commands, their options and the exit codes (`0` nothing blocks, `1` a check found a problem, `2` the command couldn't run: usage, configuration, a file that can't be read or written, git missing or too old to read history; `3` an internal error, a bug in aisignoff). New commands and options may be added. Options are given by their full names; an abbreviation such as `--decl` is a usage error, so a new option can't make it ambiguous.
- **The `--json` output** of `report` and `diff`, with [the keys listed here](report.md#json-output). It contains `"format": 1` (and `"aisignoff"`, the version that wrote it). New keys may appear in a minor release; a key that is removed, renamed or changes its meaning raises `format`, which (from 1.0) only happens in a major release. Readers should check `format` and ignore keys they don't know. Of `check-pr`'s JSON, only the [verdicts, the applicability and the identity of the comparison](commands.md#stable-keys) are stable.
- **The badge files** written by `aisignoff badge`: their names and the [shields.io endpoint](https://shields.io/badges/endpoint-badge) schema.
- **The record files** of the review folder (format `version = 1`) and the grammar of commit messages and descriptions: add-only records stay readable beyond 1.x.

**The preview stays an estimate.** The check of a pull request uses a clean, synchronized candidate. For landing attribution, use a verified merge preview. Git pairing, units and the author of the landing commit can affect the final levels or names. A working estimate also reflects local content, and reads a converted file (UTF-16, Git LFS) as the working tree has it. The landed result counts ([contract 2.6](contract.md#s2-6)).

## Fixes

A minor or patch release may correct a result that contradicts the contract, or decide a case that the contract or the [known limitations](limitations.md) of 1.0.0 leave open. It never changes a result that they decide correctly. The changelog lists a fix with what changes for which inputs: under **Levels** if it changes levels, names, findings or whether plain `lint` passes, else under **Fixed**. Pin an exact version in CI to raise such changes on purpose.

What counts is, in this order: the contract, the pages it names as published with 1.0.0, the conformance corpus, and where none of them decides a supported input, what 1.0.0 does. If two differ, a release corrects the later one in this order. This page is only a summary.

## Deprecations

Deprecations come at least six months and one minor release before 2.0, with the replacement named.

## What may change in any release

The [contract](contract.md#10-not-covered) has the full list.

- The wording and layout of human-readable output: `lint` messages, `report` text and Markdown tables, `diff` text. Parse `--json` instead.
- The look and behaviour of the [HTML folder report](report.md#the-interactive-report), including the colours.
- Warnings. A new warning may appear in a minor release, so `--strict` of `lint` and `check-pr`, which fails on warnings, can become stricter. Plain `lint` doesn't fail on a warning. A message about a landed commit, which the repository could only act on by rewriting history, is a note, never a warning.
- The gate's policy and the recognition of model names and self-checks, so the check of a new pull request can become stricter. Plain `lint` never judges them.
- The diagnostics of `check-pr`: every key of its JSON that isn't [stable](commands.md#stable-keys).
- The Python modules inside the package. aisignoff is a command-line tool; importing it from Python isn't a supported interface.
- Supported Python versions. A minor release may drop a Python version that has reached its end of life. It currently needs Python 3.11 or later, on Linux, with git 2.34 or later.

## Versions

The release candidates `1.0.0rc1` to `1.0.0rc10` came between 0.14 and 0.15.0 and are yanked on PyPI: `pip install aisignoff` chooses the newest 0.x release, and 0.15.0 and later have everything they had. If a workflow still pins a release candidate, pin an exact 0.x release instead. A range such as `>=1.0.0rc6` doesn't include any 0.x release, and will pull in 1.0.0 as soon as it is published.

`SIGNOFF.toml` of an earlier format (`version` 1 to 3) is no longer read: [Upgrading](migrating.md) links the documentation of the last release that converts it. The [changelog](changelog.md) lists what changed in each release.
