# Reviews

A line's reviews start with what its owner declared (its human review; its AI review is A0), and are raised by records: a person's review in `SIGNOFF.toml`, an independent AI review in a record file of the review folder, also the review of a change before it lands. Reviews only raise levels; the deepest AI review anchors the findings. Reviews need `[history]` (in [static mode](files.md), an annotation declares them).

| Who | Writes | Where | Command |
|---|---|---|---|
| A person | a human review (H0–H3) | `SIGNOFF.toml` `[[attestations]]` | `attest -H` |
| An AI reviewer | an AI review (A1–A3) with its findings | a record file of the review folder | `attest -a`, `attest --self -a` |

`SIGNOFF.toml` never holds an AI review, and a record file never holds a person's review ([Who writes what](signoff-toml.md#who-writes-what)).

## What a review covers

A review names what it checked, in one of two ways:

- **A file's content** (`blob`): `aisignoff attest src/solver.py …` records the git blob hash of the file as it is (or `--at REV`, as it was then). The review covers the lines that content had, wherever they are now: it follows renames and merges, and lines changed afterwards fall back to their own commit. Use it when the reviewer read the whole file.
- **A commit's lines** (`commit`): `aisignoff attest --commit 6686c01 …` covers the lines that commit landed on the default branch and that are still there, in every file or in the files named. Use it for a review of a pull request's diff after it landed: name its merge or squash commit.
- **The change it is part of** (`commit = "self"`): `aisignoff attest --self …` on a pull request's branch covers the lines of the commit that lands the pull request, its merge or squash commit, in every file or in the files named. Use it for the review of a change before it lands: the reviewer adds the record and the report to the branch.

```toml
[[attestations]]
commit = "6686c01e2f4b..."
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI) [effort=high], reviews/pull14.md"
AI-Review-Findings = "minor"
```

A review is a declaration: aisignoff can't verify who reviewed or how. It records the level, the reviewer and the report, and the [gate](gate.md) checks the reviewer before the merge.

## A person's review

```bash
aisignoff attest src/solver.py -H H2 --reviewed-by "Jane Doe"
```

appends an `[[attestations]]` entry to `SIGNOFF.toml`. The line's human review is the highest of its owner's and those of the reviews that cover it. A pull request can add such entries, but can't remove one that still covers lines.

## The review folder

Independent AI reviews go into the review folder, `reviews/` (or `[review] dir`): the review of a change on its branch, a later review in a pull request of its own.

- **Record files** are the `.toml` files directly in the folder: an optional `version = 1` and `[[attestations]]` tables with `AI-Review` (A1–A3), `AI-Reviewed-by` and `AI-Review-Findings`, nothing else. `aisignoff attest -a` writes a new one (`--to` names it). Other files are evidence: the reports, and in subfolders the new tests and scripts of an A3 review, which are never read as records.
- **Add-only.** The folder keeps every review as it was recorded: a change may add files, never modify, delete or rename one. A later review, such as the one of a fix, goes into a new file. Two exceptions: deleting a record file that covers no line any more, and moving the whole folder with `[review] dir`.
- **Its files need no declaration,** and a pull request that only adds files to it declares nothing: it is a review, and its records name what they reviewed by a commit's hash or a file's content, never `self` (its landing commit lands no line). A pull request that changes anything else (a change) may add only records of its own review, every entry `commit = "self"`; its description declares generation and human review only.
- **The check before the merge** judges every record a pull request adds: its findings, for A2 and A3 its report (a link, or a file the pull request adds or modifies), and the gate's rules for the reviewer. For a change, the gate reads its AI review from its `self` records, as it read the A box of the description before 0.37: their level for `min-ai` (a change without one is A0), and their reviewer against the description's `Assisted-by`.

`aisignoff guide --role review` prints the brief for an AI reviewer.

## How reviews combine

For each line and each review axis:

1. **The level is the highest** of the owner's and those of the reviews that cover the line. A review never lowers a level.
2. **The findings are anchored at the deepest review.** Of the AI reviews of A1–A3 that gave findings and cover the line, the *anchor* is the one recorded last at the highest level. The line shows the most severe finding of the anchor and of every review recorded after it.
3. **On a tie of levels,** the names shown for the AI review are those of the review recorded last. For the human review, they are those of the last covering `[[attestations]]` entry of `SIGNOFF.toml`, by its position in the file (an attestation's before the owner's), whenever each entry was added.

Reviews count in the order they were recorded: a record file by the commit of the default branch that added it (a file moved with the review folder keeps its place), and the records of a change that hasn't landed last. Records added in one commit count by the path of their file, each file's entries in their order. A change's `self` record is recorded by the commit that lands the change.

| Reviews of a line, in the order recorded | Result |
|---|---|
| A3 finds `critical`, then A1 finds `none` | **A3, F3**: a shallower review can't clear a finding |
| A2 finds `major`, then A2 finds `none` | **A2, F0**: a review as deep clears it |
| A3 finds `none`, then A1 finds `minor` | **A3, F1**: any later review can raise one |
| The change's `self` record is A2 with `minor`, then a record A1 finds `none` | **A2, F1** |
| The line is changed after the reviews | **F-** until a review covers it again |

**Fixing a finding.** The author fixes it in a change of their own; the lines the fix touches go back to F-, the others keep the finding. The next review, at least as deep as the deepest review of those lines (the anchor), attests both commits in one record file, the one with the finding and the fix, and sets the findings of all their lines. The author never clears a finding: that would be a review of their own work.

## Starting fresh

A review isn't a property of a line, as its generation is: it can always be done again. When the AI reviews of a repository are wrong, incomplete or break a rule, start them fresh instead of repairing each:

```toml
[history]
ai-reviews-since = "3f9c2a1e0b7d4c6a8e9f1b2c3d4e5f6a7b8c9d0e"   # a commit of the default branch, by its full hash
```

- Every AI review recorded up to that commit, its own included, counts for nothing: the record files the folder had by then, `self` records included. Their lines are A0 and F-.
- Reviews recorded after it count as always, also fresh records that review older code. Run a fresh review and record it.
- Generation and human review don't change. A record file reset this way covers no line, so a pull request may delete it.
- Like the rest of `[history]`, it is a protected setting: commit it to the default branch directly. Move it forward to start fresh again.

## Records that cover no line

Lines go away: a file is deleted, an attested file is rewritten, a commit's lines are all replaced. A record of them changes no level any more. That is no error: `lint` notes how many records cover no line, and [`aisignoff gc`](commands.md#gc) deletes them, the entries of `SIGNOFF.toml` and the record files whose entries all cover none. git keeps every record, so a report of an older commit still sees them. An entry that names a file or commit that was never in the history is an error.
