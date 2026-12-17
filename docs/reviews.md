# Reviews

This page explains reviews in history mode: what a review is, where it is recorded, which lines it covers, and how several reviews of a line combine. Read it to understand the review levels and findings in a report. [Record a review](record-a-review.md) has the steps; the [contract](contract.md#44-the-review-folder) has the rules.

A line's reviews start with what its owner declared: its human review, and an AI review of A0. Recorded reviews raise them, and never lower them. In [static mode](files.md), an annotation declares the reviews instead, and nothing on this page applies.

## Who records what

| Who | Records | Where | Command |
|---|---|---|---|
| A person | a human review, H0–H3 | an `[[attestations]]` entry of `SIGNOFF.toml` | `attest -H` |
| An AI reviewer | an AI review, A1–A3, with its findings and report | an `[[attestations]]` entry of a record file in the review folder | `attest -a`, `attest --self -a` |

`SIGNOFF.toml` never holds an AI review, and a record file never holds a person's review ([Who writes what](signoff-toml.md#who-writes-what)). A review is a declaration: aisignoff can't verify who reviewed, or how. The [gate](gate.md) checks the reviewer that a pull request names before the merge.

## What a review covers

A record entry names its *target*, the thing that was reviewed. There are three kinds:

- **A file's content** (`path` and `blob`): the reviewer read the whole file as it was then. The entry covers the lines of the file that still come from that content.
- **A commit's lines** (`commit`, optionally `path`): the reviewer read the diff of a landed commit, such as a pull request's merge or squash commit. The entry covers the lines that commit landed and that are still there, in every file or in the one named.
- **The change it is part of** (`commit = "self"`, with `path` and `blob`): the reviewer read a pull request's change to that file before the merge. Once landed, the entry covers the lines that the pull request's landing commit lands in the file ([A `self` record and the branch](#a-self-record-and-the-branch)).

A review is of all of its target: an A1 entry says that the whole diff, or the whole file, was reviewed ([What it covers](levels.md#ai-review-a0-to-a3)). A reviewer who read only part of a change names the files it read; the others have no AI review. Lines are never named in a record: the finest unit is a file of a commit, and the report names the lines.

### A file's content

A content review binds to one *file sequence*: the file through its history on the default branch's first-parent history.

- **What continues a sequence:** the same path, and a rename that git pairs in the whole-tree diff of a first-parent commit. A change of the executable bit keeps it.
- **What ends it:** deleting the file and adding it again, a change between a regular file and a symbolic link, and the file leaving the project.
- **Which lines it covers:** where the file has exactly the reviewed content, every line. Otherwise, the lines whose origin (the commit, path and line that `git blame` gives) matches the latest snapshot of the file that had the reviewed content.
- **No content, no review:** content that never was on the default branch gives no coverage, and the check before the merge refuses a new record of it. Content that only a topic branch held is gone after a merge or a squash.
- **An exact restoration** of reviewed content in the same sequence is covered again.

### A commit's lines

A commit review covers the lines whose origin is that commit, inside the project. With a `path`, only those whose origin is that path at the commit; the path names the file as the commit had it, and must be a file the commit changed.

- One origin can appear in more than one current file, such as after a rename and a copy. Each of them is covered.
- A file that leaves the project and comes back doesn't bring its commit reviews back.
- An entry whose commit isn't on the default branch's first-parent history, or whose `path` names no file the commit changed, is an error of `lint`, and covers no line.

## A person's review

A person who reviews landed code records it in `SIGNOFF.toml`:

```toml
[[attestations]]
path = "src/solver.py"
blob = "ea743618ff6e9efc040fe434725239c7c5ebf113"
Human-Review = "H2"
Reviewed-by = "Jane Doe"
```

- The line's human review is the highest of its owner's and those of the entries that cover it. On a tie of levels, the names are those of the last covering entry in the file.
- The path and blob of a content entry must occur together in exactly one file sequence. If one name and content occur in two sequences, the entry is ambiguous: it gives no credit, and `lint` names it.
- `SIGNOFF.toml` is protected. A pull request that adds an entry is reported by [Protection](protection.md), and the host decides who may land it. A pull request can remove an entry only once it covers no line.

## The review folder

AI reviews go into the review folder: `reviews/`, or the folder `[review] dir` names. Its files need no declaration.

- **Record files** are the `.toml` files directly in the folder. Each holds an optional `version = 1` and one or more `[[attestations]]` tables: a target, `AI-Review` (A1–A3), `AI-Reviewed-by`, `AI-Review-Findings`, and for A2 and A3 `AI-Review-Report`. A record file that isn't valid stops every command that works out lines (exit code `2`) until it is fixed or deleted.
- **Evidence** is every other file: the reports, and the tests and scripts of an A3 review, in subfolders too. It is never read as a record.
- **Add-only.** The folder keeps every review as it was recorded. A pull request may add files, but not modify, rename or delete a file the default branch has. The exceptions: deleting a record file that covers no line, deleting a record file that isn't valid, and moving the whole folder.
- **Which pull request adds what.** A *change*, a pull request that changes anything outside the folder, may add only its own review: record files whose entries are all `self`. A *review*, a pull request that only adds files to the folder, records reviews of what has landed: of a commit or a file's content, never `self`, since its landing commit lands no line. A review declares nothing in its description; opened by a bot, it still names its [responsible person](history.md#pull-request-descriptions).
- **Moving the folder.** In one commit, change `[review] dir` and move every file, evidence included, to the same relative path in the new folder, with the same type, mode and bytes. The new folder starts without tracked files. An exact move keeps each record's place in the order of recording.
- **Turning it off.** `[review] dir = ""` turns the folder off: every line's AI review is then A0, and the old files become ordinary project files. A folder that is turned on again, or the folder of a repository that switches to history mode, starts without tracked files.

### The report of a review

A new A2 or A3 entry gives its report in `AI-Review-Report`. An A1 entry may give one too.

```toml
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI) [effort=high]"
AI-Review-Report = "reviews/pull14.md"
```

- **The value** is one string: the path of a file or a link, nothing else.
- **A path** starts at the project root and is spelled as git tracks the file: `reviews/pull14.md`, not `./reviews/pull14.md` or an absolute path. The file is a regular file that the pull request adds or changes.
- **A link** starts with `http://` or `https://`, names a host and has no spaces. aisignoff never fetches it, so it may be private.
- **`AI-Reviewed-by` names models only.** An item there with a slash, or the suffix of a document (`.md`, `.pdf`, …), is an error: the report goes into `AI-Review-Report`. Name a model without a slash (`Claude Opus 5.5 (Anthropic)`, not `anthropic/claude-opus-5.5`), and put a note after the model's name and a comma (`Claude Opus 5.5 (Anthropic), new session`).

## A `self` record and the branch

A `self` entry is the review of a change, added to its branch before the merge. It names the file and the content (`blob`) that the reviewer read. The check before the merge compares each entry that the change adds with the committed candidate:

- **The file must still be that content.** If the file changed after the review, by a later push, a fixup folded into an earlier commit, or a merge from the target, the check fails and names the file. The file needs a new review. Whitespace counts too, whatever `ignore-whitespace` says. A change of the executable bit, or a symbolic link with the same target text, keeps the entry fresh.
- **The change must change the file.** An entry of a file that the target has unchanged, or that the candidate doesn't have, fails. A file the change deletes needs no entry.
- **The entry must name its file and content.** An entry without `path` or `blob` fails. `attest --self` writes one entry per file.
- **An overridden file gets none.** A file under [`precedence = "override"`](files.md#precedence-override) is held at A0, and a new `self` entry of it fails.
- **Nothing else is checked:** not which commit holds the record, and not what comes after it. A rebase, a merge from the target or a push that leaves the reviewed files as they were keeps the review.

A file of the change without an entry has no AI review: its lines are A0. Once landed, a `self` entry covers every line the landing commit lands in its file, whatever its `blob` says. That includes lines of a stacked branch that landed with the change and that its reviewer didn't read ([known limitations](limitations.md#reviews-are-declarations)).

## How reviews combine

For each line and each review axis:

1. **The level is the highest** of the owner's and those of the reviews that cover the line.
2. **The findings are anchored at the deepest review.** Of the AI reviews of A1–A3 that gave findings and cover the line, the *anchor* is the last commit that recorded one of the highest level. The line shows the most severe finding of every such review that the anchor or a later commit recorded.
3. **On a tie of levels,** the names shown for the AI review are those of all reviews of that level that the last of their commits recorded, in the order of their record files' paths and entries. For the human review, they are those of the last covering entry of `SIGNOFF.toml`.

**The order of recording.** Reviews count in the order they were recorded: a record file by the commit of the default branch that added it, its *recording commit*. The reviews that one commit records count at once, whatever their files are called. A change's `self` records are recorded by the commit that lands it; before that, the records of the change under check count last. The order is by recording, not by the content a review saw: a review of older content recorded later counts after an earlier one, on the lines that content had.

| Reviews of a line, in the order recorded | Result |
|---|---|
| A3 finds `critical`, then A1 finds `none` | **A3, F3**: a shallower review can't clear a finding |
| A2 finds `major`, then A2 finds `none` | **A2, F0**: a review as deep clears it |
| A3 finds `none`, then A1 finds `minor` | **A3, F1**: any later review can raise the findings |
| The change's `self` record is A2 with `minor`, then a record A1 finds `none` | **A2, F1** |
| Two reviewers of one change, recorded by its landing commit: A2 finds `none`, A1 finds `major` | **A2, F2**: recorded at once, so the findings of both count |
| A changed line, with no review with findings since | **F-** |

### A further round

A further round of review on the same branch, before the merge, records a new review of the files that changed. `aisignoff attest --self` records each file as it is at `HEAD`, and removes from the record files the branch added the `self` entries that review nothing of the change any more, another reviewer's included:

- those of the files it records that name another content, a state that is gone;
- those of files that the change no longer has or no longer changes (renamed, deleted, changed back).

A record file left without entries is deleted. Entries that still match stay, and count together with the new ones. Reports stay too: the new report is a new file. Record files that the branch's start point already has are never touched.

**Fixing a finding.** The author fixes a finding, never the reviewer. Before the merge, the fix changes a reviewed file, and the reviewer reviews it again. After the merge, the fix is a change of its own: its new lines are F- until a review with findings covers them, and the other lines keep the finding. A review at least as deep as the anchor, of both the commit with the finding and the fix, clears it. The author never clears a finding: that would be a review of their own work.

## Starting fresh

A review isn't a property of a line, as its generation is: it can always be done again. When the AI reviews of a repository are wrong, incomplete or break a rule, they are started fresh rather than repaired one by one:

```toml
[history]
ai-reviews-since = "3f9c2a1e0b7d4c6a8e9f1b2c3d4e5f6a7b8c9d0e"   # a commit of the default branch, by its full hash
```

- **Every AI review recorded up to that commit counts for nothing,** its own included: the record files the folder had then, `self` records too. Their lines are A0 and F-, unless a later review covers them.
- **Reviews recorded after it count as always,** also those of older code.
- **Generation and human review don't change.**
- **A record file reset this way covers no line,** so a pull request may delete it.
- **It is a protected setting.** [Protection](protection.md) reports a pull request that sets or moves it.

To work out when the remaining reviews were recorded, aisignoff starts at the review folder of that commit and follows the later changes of the folder. The configuration at that commit and the later ones must be readable; older ones need not be. Generation and human review still use the whole history.

A good review among those reset can be recorded again, with its original target. A review recorded again counts as recorded now. [Fix mistakes](fixing.md#a-landed-ai-review-is-wrong) has the steps.

## Records that cover no line

Lines go away: a file is deleted, a reviewed file is rewritten, all the lines of a commit are replaced. A record of them changes no level any more. That is no error: `lint` notes how many records cover no line, and [`aisignoff gc`](commands.md#gc) deletes them. git keeps them, so a report of an older commit still sees them. An entry that names a file or commit that never was in the history is an error.

A reformatting commit owns the lines it touched until a follow-up lists it in the ignore-revs file. In between, the records of those lines may cover none. List the reformatting before you run `gc` ([Fix mistakes](fixing.md#a-reformatting-owns-lines-it-didnt-write)).

## Reverting a reviewed change

A change carries its review: its `self` record and its report. `git revert` of its landing commit deletes both. The record may go, since it covers no line once its lines are gone. The report may not: the folder keeps every review as it was recorded, so the check before the merge fails the revert and names the report to keep. [Fix mistakes](fixing.md#revert-a-reviewed-change) has the steps.

## On the default branch directly

A commit made on the default branch directly, not through a pull request, is a maintainer's act that no check sees. For the records it does what the rules say:

- **Deleting a record file** removes its reviews.
- **Editing a record file in place** keeps the commit that added it: its place in the order of recording, and the commit its `self` entries name, with the entries it holds now.
- **Deleting a record file and adding it again** records it anew, by the commit that adds it again.
- **Deleting a person's `[[attestations]]` entry** from `SIGNOFF.toml` withdraws it, also while it covers lines, which a pull request can't do.

## Older records

Records that landed before the current rules are read as they were written:

- a report given as the last item of `AI-Reviewed-by` (before 0.59) is shown as a name;
- a `self` entry without `blob`, with or without a `path` (0.37 to 0.40), covers what its landing commit lands, in its file or in every file;
- a record without findings counts with its level, and leaves the findings of its lines as they were.
