# Changelog

This page is for anyone who raises the version of AIsignoff that a repository pins. It lists what changed in each release from 1.0.0 on. The 0.x releases are in the [changelog of 0.x](changelog-0x.md).

Every entry starts with one of these words ([contract 1.4](contract.md#s1-4)):

| Word | What it means |
|---|---|
| **Breaking** | a breaking change, in a major release only |
| **Levels** | a fix that changes levels, names or findings, or whether plain `lint` passes ([contract 3](contract.md#3-fixes-that-change-levels)) |
| **Deprecated** | something that 2.0 removes or changes, at the earliest three months after this release, with its replacement ([contract 1.3](contract.md#s1-3)) |
| **Added** | a new command, option, key or feature |
| **Fixed** | a fix that changes no level |
| **Changed** | something the contract doesn't cover, such as the text of messages ([contract 10](contract.md#10-not-covered)) |

[Compatibility](compatibility.md) says what a 1.x release keeps.

## 1.0.0 (unreleased)

The first stable release. It follows 0.68.0 and doesn't change what AIsignoff does: the levels of every line, the exit codes and the output are those of 0.68.0. To upgrade a repository from an earlier 0.x release, follow [Upgrading to 1.0](migrating.md).

- **Changed: the [1.0 contract](contract.md) is in force.** From this release on, AIsignoff follows semantic versioning. A 1.x release keeps every stable observation on a supported input. Fixes that change levels follow the three conditions of [section 3](contract.md#3-fixes-that-change-levels).
- **Changed: the documentation is new.** It has concept pages, guides for tasks and reference pages. New pages are the [glossary](glossary.md), [Record a review](record-a-review.md), [Work with AI agents](agents.md) and [Fix mistakes](fixing.md).
- **Changed: the package description and the documentation no longer compare AIsignoff with REUSE.**
- **Changed: the upgrade notes and the changelog of 0.x are archive pages:** [Upgrading, older steps](migrating-0x.md) and the [changelog of 0.x](changelog-0x.md). [Upgrading](migrating.md) now has the steps from any 0.x release to 1.0 on one page. The message of `lint` and `report` about the options that 0.61 removed links to "To 0.61" at its new place.

## 0.x in short

The [changelog of 0.x](changelog-0x.md) has every release. In short:

- **Files, then lines.** AIsignoff began with declarations of files in `SIGNOFF.toml`. That is static mode. History mode (`[history]`) declares each line by the commit that landed it on the default branch, read with `git blame --first-parent`.
- **Who writes what.** `SIGNOFF.toml` became the file a person signs off: annotations, a person's reviews, corrections of commits. AI reviews went into record files of the review folder. Since 0.37, a commit message declares no AI review.
- **Findings.** An AI review records the most severe finding it made. Reports show it as the findings level, F0 to F3.
- **The gate** (from 0.28) holds the rules for the check before the merge: which models may write a path and which reviews it needs. It never applies to what has landed.
- **One check of a pull request.** Since 0.61, `check-pr` gives two results, Candidate and Protection, and `protect` shows the protected changes alone.
- **The contract.** Independent reviews of the later 0.x releases settled the rules that 1.0 freezes.
- **Release candidates.** `1.0.0rc1` to `1.0.0rc10` came between 0.14.0 and 0.15.0. They are yanked on PyPI ([Compatibility](compatibility.md#versions)).
