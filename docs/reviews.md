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
- **The change it is part of** (`commit = "self"`): `aisignoff attest --self …` on a pull request's branch covers the lines of the commit that lands the pull request, its merge or squash commit, in every file or in the files named. Use it for the review of a change before it lands: the reviewer adds the record and the report to the branch, in a commit of their own. The record names no content, so the check before the merge holds it to what the branch had when it was committed ([below](#a-self-record-and-the-branch)). `attest --self` lists the files of the change that the record covers (against the default branch): a reviewer who read only part of the change names its files instead (`aisignoff attest --self PATH…`).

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
- **Add-only.** The folder keeps every review as it was recorded: a change may add files, never modify, delete or rename one the default branch has. A later review, such as the one of a fix after it landed, goes into a new file. Two exceptions: deleting a record file that covers no line any more, and moving the whole folder with `[review] dir`. Before the merge, the record files a change adds are its own: a further round of review on its branch replaces them ([A further round](#a-further-round)).
- **One review of each target.** Among the entries that one pull request adds, no two may name the same target: two `self` entries with the same `path`, a `self` entry without `path` (it covers every file) next to any other `self` entry, the same for a commit named by its hash, and two entries with the same `path` and `blob`. The check before the merge fails each such pair. A further round on the same branch replaces the first: `aisignoff attest --clear` removes its record, and the new record is committed together with the removal ([A further round](#a-further-round)). The report of the first round stays in the folder; the new report is a new file. A later pull request may review the same target again: that is the review after a fix that landed.
- **Its files need no declaration,** and a pull request that only adds files to it declares nothing: it is a review, and its records name what they reviewed by a commit's hash or a file's content, never `self` (its landing commit lands no line). A pull request that changes anything else (a change) may add only records of its own review, every entry `commit = "self"`; its description declares generation and human review only.
- **The check before the merge** judges every record a pull request adds: its findings, for A2 and A3 its report (a link, or a file the pull request adds or modifies), and the gate's rules for the reviewer. For a change, the gate reads its AI review from its `self` records, as it read the A box of the description before 0.37: their level for `min-ai` (a change without one is A0), and their reviewer against the description's `Assisted-by`.

## A `self` record and the branch

A `self` record says which lines it covers (those of the commit that lands the change), not which content the reviewer saw. So the check before the merge holds it to the branch: **the review of a change is the last commit of its branch**, so that it covers everything the pull request lands. Nothing counts until the merge into the default branch.

The *change's commits* are the commits of its tip that the base branch doesn't have. The tip is `HEAD`, or, when `HEAD` is a merge whose first parent the base has (the merge preview a pull request's CI run checks out), that merge's second parent. The *record's commit* is the last of the change's commits that changed the record file. For each record file, the check reports the first of these that fails:

1. **The record's commit holds the review and nothing else.** It changes no file outside the review folder against its parent, and it is no merge. A record committed together with code fails, and so does the review of a stacked pull request squashed into its base branch.
2. **Nothing but reviews after the review.** Every commit of the change that isn't the record's commit or one of its ancestors changes no file outside the review folder (a merge against its first parent). A commit that only adds to the review folder may follow: a second reviewer's record, a report. The one exception is a merge **from** the base branch into the change (`git merge main` on the branch, the host's *Update branch*): it passes when the change's diff against the base is the same before and after it, so that it only brings the base's commits. A merge from the base branch that resolves a conflict in a file of the change changes that diff, and is content after the review.

The check names the commit after the review (its short hash and subject) and the files it changes. The way on is to review the change as it is now and record it as the last commit: `aisignoff attest --clear`, then `aisignoff attest --self …`, committed together ([A further round](#a-further-round)).

- A `self` entry with a `path` is judged over the whole change too: the review is the last thing on the branch, whatever it covers.
- The exception for a merge from the base branch compares the change's diff file by file, each from its merge base with the base branch, by the lines it removes and adds, without their line numbers. The lines are compared exactly, also their whitespace, whatever `ignore-whitespace` says. Any other commit after the review fails when it changes a file outside the review folder, whatever it changes there.
- **Stacked pull requests.** A stacked branch landed into the change before its final review, by a merge commit, a squash or a rebase, is covered by that review. Landed after it, a merge commit or a squash commit brings content after the review, and fails. A stacked branch whose own review is its last commit, rebased or fast-forwarded into the change, leaves that review at the tip: it passes as the review of the whole change, which is what it declares ([known limitations](limitations.md#reviews-are-declarations)). A reviewer who read only the stacked branch's own diff names its files (`attest --self` lists the files the record covers), or leaves the review to the pull request into the default branch.
- The check works on commits. A record file that isn't committed yet is the review of the work tree as it is, with nothing to compare; changes that aren't committed don't count.
- In history nothing is checked: after a squash the branch's commits are gone, and a `self` record that landed covers every line its landing commit lands in the files it covers ([known limitations](limitations.md#reviews-are-declarations)).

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

### A further round

A further round of review on the same branch, before the merge, replaces the first: `aisignoff attest --clear`, then a new record (`aisignoff attest --self …`), committed together as one commit, the last of the branch (the removal of the old record and the new record). The new review stands on its own, also when it is shallower than the first: the first is gone. There is no way to add a round to a record: a change records one review of each target.

`--clear` deletes, in the work tree, the record files of the review folder that the branch's start point (its merge base with the default branch) doesn't have. It never touches a record file the start point has, nor the reports and evidence: it names the reports the removed entries named, so that you can delete those the branch added. It refuses on the default branch, where every record has landed (a landed review is reset with [`ai-reviews-since`](#starting-fresh)), and takes no other option. It is no safeguard: the files could be deleted by hand, and the check before the merge judges only what the branch holds.

**Fixing a finding.** After the change has landed, the author fixes it in a change of their own; the lines the fix touches go back to F-, the others keep the finding. The next review, at least as deep as the deepest review of those lines (the anchor), attests both commits in one record file, the one with the finding and the fix, and sets the findings of all their lines. Before the merge, on the same branch, the fix is content after the review, and the reviewer reviews the change again, the earlier findings included: `aisignoff attest --clear`, then a new record, committed together as the last commit. The author never clears a finding: that would be a review of their own work.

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
- **A good review among those reset** is recorded again by a review pull request: a new record file that names the change's landing commit by its full hash (`aisignoff attest --commit <merge or squash commit> -a …`), since a `self` record can't be reused (a review pull request lands no line), with its report linked by URL or copied into the folder under a new name (the old file is an earlier review's).

## Records that cover no line

Lines go away: a file is deleted, an attested file is rewritten, a commit's lines are all replaced. A record of them changes no level any more. That is no error: `lint` notes how many records cover no line, and [`aisignoff gc`](commands.md#gc) deletes them, the entries of `SIGNOFF.toml` and the record files whose entries all cover none. git keeps every record, so a report of an older commit still sees them. An entry that names a file or commit that was never in the history is an error.

A reformatting commit owns the lines it touched until it is listed in the ignore-revs file, which can only be done after it has landed; in between, the records of those lines cover none. List a reformatting commit in the ignore-revs file before you run `gc`.

## Reverting a reviewed change

A change carries its review: its `self` record and its report. `git revert` of its landing commit (GitHub's *Revert* button) deletes both. The record may go, since it covers no line once its lines are gone; the report may not, since the folder keeps every review as it was recorded, and the check before the merge fails the revert. Keep the report in the revert: `git checkout <base> -- reviews/<report>`, and commit it to the revert's branch. The check's message names the file.

## On the default branch directly

A commit made on the default branch directly (the way protected settings change) is a maintainer's act that no check sees. For the records it does what the rules say:

- **Deleting a record file** removes its reviews: its lines fall back to their other reviews. A pull request can delete only a record file that covers no line.
- **Editing a record file in place** keeps the commit that added it: its place in the order of recording, and the commit its `self` entries name, with the entries it holds now. The upgrade steps of [Upgrading](migrating.md) do this; for anything else, record a new review instead.
- **Deleting a record file and adding it again** records it anew, by the commit that adds it again, which its `self` entries then name.
- **A person's wrong `[[attestations]]` entry** in `SIGNOFF.toml` is withdrawn by deleting it there, in such a commit: a pull request can't remove an entry that still covers lines.
