# Compatibility

aisignoff is at 0.65.0. While the format still changes, it stays below 1.0: a 0.x release may change what this page lists, with a **Breaking** note in the [changelog](changelog.md), so pin an exact version in a workflow or a pre-commit hook. From 1.0.0 on, it follows [semantic versioning](https://semver.org), and this page lists what that covers. The exact terms are in the draft of the [1.0 contract](contract.md).

## What 1.x will keep stable

From 1.0, a minor or patch release (1.1, 1.0.1, …) won't break any of these; breaking one will need 2.0.

- **The levels.** The three axes, their names (`AI-Generation`, `Human-Review`, `AI-Review`), the levels G0–G3, H0–H3 and A0–A3 and their meaning.
- **The names.** `Assisted-by`, `Reviewed-by` and `AI-Reviewed-by`, and the lines `AI-Review-Findings` and `AI-Review-Report`.
- **The record, and the gate's file format.** `lint` of what has landed, with its fixed keys and hard rules, is what 1.x keeps. The [gate](gate.md), the check before the merge with the rules a repository and its organisation configure, keeps its commands, and the syntax and evaluation of its file format 1 as its rules file, ranking and rules are described now. New kinds of rules may be added, and its policy may change in any release: the models of a ranking and their tiers, how model names and self-checks are recognised, how the organisation's default is found. It never applies to what has landed.
- **[`SIGNOFF.toml`](signoff-toml.md)**, format `version = 4`. A file that is valid today stays valid and keeps its meaning. Every key must be understood: an unknown key is a configuration error, never ignored. Should a later release add a key, a repository that uses it sets `requires-aisignoff`, and an older release says which release it needs.
- **[Line-level](history.md) declarations**: commit trailers, the pull request template's checkboxes, `[[commits]]` and `[[attestations]]`, and the rules that decide which declaration a line takes. A line keeps its levels when you upgrade, unless a release fixes behaviour that contradicts these docs; the changelog names such a fix. Every line is worked out from the whole history on each run, so pin the version your CI uses and raise it on purpose. The levels don't depend on the git configuration of the user or the machine (aisignoff runs git without it, pins the settings that would change them, and ignores text conversion and replace refs), but git's line diff can change between git releases, so a container image with a fixed git keeps them exactly. The checks that judge words (a self-check, a different model) apply only to new declarations, before the merge, so a release that recognises more never fails history. What the line model can't express, and what is best effort, is on the page [Known limitations](limitations.md).
- **The [conformance corpus](contract.md#3-fixes-that-change-levels)** (`tests/conformance/`): small histories with the levels each line must get. Every 1.x release gives their results; new cases may be added, and a manifest of their hashes shows any change of an existing one.
- **[Commands](commands.md)**: the commands, their options and the exit codes (`0` all fine, `1` `lint` found a problem, `2` the command couldn't run: usage, configuration, a file that can't be read or written, git missing or too old to read history; `3` an internal error, a bug in aisignoff). New commands and options may be added. Options are given by their full names; an abbreviation such as `--decl` is a usage error, so a new option can't make it ambiguous.
- **The `--json` output** of `report` and `diff`, with [the keys listed here](report.md#json-output). It contains `"format": 1` (and `"aisignoff"`, the version that wrote it). New keys may appear at any time; a key that is removed, renamed or changes its meaning raises `format`, which (from 1.0) only happens in a major release. Readers should check `format` and ignore keys they don't know. Of `check-pr`'s JSON, only the [verdicts, the applicability and the identity of the comparison](commands.md#stable-keys) are stable.
- **The badge files** written by `aisignoff badge`: their names and the [shields.io endpoint](https://shields.io/badges/endpoint-badge) schema.
- **The record files** of the review folder (format `version = 1`) and the grammar of commit messages and descriptions: add-only records stay readable beyond 1.x.

Two things stay deliberately open:

- **Fixes that change levels.** A release may fix a result that contradicts the contract, or decide a case the contract expressly leaves open (or the [known limitations](limitations.md) of 1.0.0 name as open), under **Levels** in the changelog, with what changes for which lines; it never changes a result the contract and the corpus decide correctly. Where they say nothing about an input, the behaviour of 1.0.0 stays. Where this page and the contract differ, the contract counts. The pages the contract names as of 1.0.0 (the level tables, the `SIGNOFF.toml` reference, the command reference, the JSON keys) are part of the baseline for what they are named for: a release corrects whichever of such a page and the code is wrong, under **Fixed**. Pin an exact version in CI to raise such changes on purpose.
- **The preview.** The check of a pull request uses a clean, synchronized candidate. For landing attribution, use a verified merge preview. Git pairing, units and the author of the landing commit can affect the final levels or names. A working estimate also reflects local content and conversion. The landed result counts ([contract 2.6](contract.md#2-what-a-result-depends-on)).

Deprecations come at least six months and one minor release before 2.0, with the replacement named.

## What may change in any release

- The wording and layout of human-readable output: `lint` messages, `report` text and Markdown tables, `diff` text. Parse `--json` instead.
- The look and behaviour of the [HTML folder report](report.md#the-interactive-report), including the colours.
- Warnings. A new warning may appear in a minor release, so `lint --strict`, which fails on warnings, can become stricter. Plain `lint` doesn't fail on a repository it accepted before, unless that repository relied on a bug that let an invalid declaration through. A message about a landed commit, which the repository could only act on by rewriting history, is a note, never a warning.
- The Python modules inside the package. aisignoff is a command-line tool; importing it from Python isn't a supported interface.
- Supported Python versions. A minor release may drop a Python version that has reached its end of life. It currently needs Python 3.11 or later, on Linux, with git 2.34 or later.

## Versions

The release candidates `1.0.0rc1` to `1.0.0rc10` came between 0.14 and 0.15.0 and are yanked on PyPI: `pip install aisignoff` chooses the newest 0.x release, and 0.15.0 and later have everything they had. If a workflow still pins a release candidate, pin an exact 0.x release instead. A range such as `>=1.0.0rc6` doesn't include any 0.x release, and will pull in 1.0.0 as soon as it is published.

`SIGNOFF.toml` of an earlier format (`version` 1 to 3) is no longer read: [Upgrading](migrating.md) links the documentation of the last release that converts it. The [changelog](changelog.md) lists what changed in each release.
