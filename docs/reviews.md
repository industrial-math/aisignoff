# Reviews

A line's reviews start with what its owner declared (its human review; its AI review is A0), and are raised by records: a person's review in `SIGNOFF.toml`, an independent AI review in a record file of the review folder, also the review of a change before it lands. Reviews only raise levels; the deepest AI review anchors the findings. Reviews need `[history]` (in [static mode](files.md), an annotation declares them).

| Who | Writes | Where | Command |
|---|---|---|---|
| A person | a human review (H0–H3) | `SIGNOFF.toml` `[[attestations]]` | `attest -H` |
| An AI reviewer | an AI review (A1–A3) with its findings | a record file of the review folder | `attest -a`, `attest --self -a` |

`SIGNOFF.toml` never holds an AI review, and a record file never holds a person's review ([Who writes what](signoff-toml.md#who-writes-what)).

## What a review covers

A review is of what its record covers. A1 is a new session, without the generating conversation, that reviewed everything its entries cover: for a `self` entry or a `commit` + `path` entry, the whole diff of that file in that change; for a `commit` entry without a `path`, the whole diff of the commit; for an entry of a file's content, the whole file. A reviewer who read part of a change names the files it read, and each of those is reviewed at the level declared; the change as a whole has that level only where every line it lands is covered. A2 and A3 add to A1 what [their rows](levels.md#ai-review-a0-to-a3) say.

A review names the checked content or the change that it checked:

- **A file's content** (`blob`). Use `aisignoff attest src/solver.py …` when the reviewer read the whole file. The stored path is its name at recording. `--at REV` selects earlier bytes, following the file to its name at `REV` when that path can be established. The bytes must occur in a first-parent snapshot of the file or in the current file. Content that only a topic branch held gives no review credit after either merge or squash, and the check before the merge refuses a new record of content that never landed.
- **A commit's lines** (`commit`): `aisignoff attest --commit 6686c01 …` covers the lines that commit landed on the default branch and that are still there, in every file or in the files named. Use it for a review of a pull request's diff after it landed: name its merge or squash commit.
- **The change it is part of** (`commit = "self"`, with `path` and `blob`): `aisignoff attest --self …` on a pull request's branch writes one entry per file of the change, each with the file's content at `HEAD`, the content that was reviewed. Each entry covers the lines that the commit that lands the pull request (its merge or squash commit) lands in its file. Use it for the review of a change before it lands: the reviewer adds the record and the report to the branch. The check before the merge compares each entry's content with the file as the change has it ([below](#a-self-record-and-the-branch)). A reviewer who read only part of the change names its files (`aisignoff attest --self PATH…`); a file of the change without an entry has no AI review (A0).

```toml
[[attestations]]
commit = "6686c01e2f4b..."
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI) [effort=high]"
AI-Review-Report = "reviews/pull14.md"
AI-Review-Findings = "minor"
```

A content review binds to one file sequence. Git's whole-tree rename pairs carry it through renames. Deletion and re-addition, a switch between regular file and symbolic link, and leaving the project end a sequence. An executable bit change preserves it. An exact blob match in the bound file covers every line. Otherwise the review covers only the lines in that file whose Git blame origins match the latest snapshot containing the blob. A later copy under an old name cannot extend coverage.

A commit together with a file is the finest unit of a review: an entry may give `commit` and `path`, so that a review of one commit gives each file its own findings. Its `path` names the file as that commit had it. Git blame supplies the origin path for each surviving line. A named review covers every current line with that commit and origin path, including in multiple files when Git gives them the same origin. Both forms are scoped to origins within the project at that commit. A file that leaves the project loses this coverage on return. One name, the commit's: `attest --commit` refuses a path that names no file the commit changed, and when the path is the name now of a file the commit had under another name, its message names that name. An entry whose `path` names no file the commit changed is an error of `lint`, like an entry of a commit that isn't on the default branch: it covers no line. `aisignoff attest --commit REV -a A2 --findings none --finding major=src/solver.py …` writes one such entry per eligible surviving file the commit changed. Lines are never named in a record; the report names them.

```toml
[[attestations]]
commit = "6686c01e2f4b..."
path = "src/solver.py"
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI) [effort=high]"
AI-Review-Report = "reviews/pull14.md"
AI-Review-Findings = "major"

[[attestations]]
commit = "6686c01e2f4b..."
path = "tests/test_solver.py"
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI) [effort=high]"
AI-Review-Report = "reviews/pull14.md"
AI-Review-Findings = "none"
```

A review is a declaration: aisignoff can't verify who reviewed or how. It records the level, the reviewer and the report, and the [gate](gate.md) checks the reviewer before the merge.

## A person's review

```bash
aisignoff attest src/solver.py -H H2 --reviewed-by "Jane Doe"
```

appends an `[[attestations]]` entry to `SIGNOFF.toml`. The line's human review is the highest of its owner's and those of the reviews that cover it. A pull request can add entries and can remove a claim once it covers no line. For a content claim, the path and blob must occur together in exactly one first-parent file sequence. Reusing the same name and bytes in a different sequence makes the entry ambiguous. `lint` identifies it, it gives no credit, and `gc` leaves it for manual repair. Re-attest under an unambiguous current name or use a commit target.

## The review folder

Independent AI reviews go into the review folder, `reviews/` (or `[review] dir`): the review of a change on its branch, a later review in a pull request of its own.

- **Record files** are the `.toml` files directly in the folder: an optional `version = 1` and `[[attestations]]` tables with a target (`path` and `blob`, or `commit` with an optional `path`), `AI-Review` (A1–A3), `AI-Reviewed-by`, `AI-Review-Report` and `AI-Review-Findings`. A new `self` entry gives all three target keys. `aisignoff attest -a` writes a new one (`--to` names it). Other files are evidence: the reports, and in subfolders the new tests and scripts of an A3 review, which are never read as records.
- **Add-only.** The folder keeps every review as it was recorded: a change may add files, never modify, delete or rename one the default branch has. A later review, such as the one of a fix after it landed, goes into a new file. Three exceptions: deleting a record file that covers no line any more, deleting one that can't be read (invalid TOML, an unknown key, an abbreviated hash), which stops the commands until it is gone, and moving the whole folder with `[review] dir`. Before the merge, the record files a change adds are its own: a further round of review on its branch replaces their entries of a state of a file that is gone ([A further round](#a-further-round)).
- **Moving the folder.** In one commit, change `[review] dir` and move every file, including evidence, to the same relative path in the new folder. Use a separate destination with no tracked files there at the start. Each pair must have the same git type, mode and bytes. Exact moves keep the recording date. In landed history, an addition with a different relative name, type, mode or bytes is recorded anew. Such a change fails the check before the merge.
- **Disabling and re-enabling.** Set `[review] dir = ""` to disable the folder. Leave the old files in place. They become ordinary project files. Use an empty folder to enable it again or to switch from static mode to history. An existing subfolder of evidence cannot become the new review folder through a move.
- **Several reviews.** A pull request may record the reviews of several reviewers, also of the same files or the same content: each records its own entries, and they combine as [How reviews combine](#how-reviews-combine) says. A later pull request may review the same target again: that is the review after a fix that landed.
- **Its files need no declaration,** and a pull request that only adds files to it declares nothing (an AI review in its description is an error, since it would be lost; opened by a bot, it still names its [responsible person](pull-requests.md#kinds-of-pull-requests)): it is a review, and its records name what they reviewed by a commit's hash or a file's content, never `self` (its landing commit lands no line). A proposal confined to that folder can also delete eligible record files without declaring the change. A proposal that also changes a path outside the folder may add only records of its own review, every entry `commit = "self"`. Its description declares generation and human review only.
- **The check before the merge** judges every record a pull request adds: its findings, for A2 and A3 its [report](#the-report-of-a-review), and the gate's rules for the reviewer. A record file that still covers a line can't be deleted: the check decides that with the coverage `gc` uses. For a change, a line's AI review is that of the `self` records that cover it, judged with the rules of the line's path: their level for `min-ai` (a file without an entry is A0; a change that lands no line, such as a deletion, meets `min-ai` without one; a file under `precedence = "override"` is exempt), and their reviewer against the description's `Assisted-by`.

### The report of a review

A new A2 or A3 entry gives its report in `AI-Review-Report`: the path of a regular file that the change adds or modifies, or a link. `attest --report` writes it. An A1 entry may give one too, which is checked the same way.

```toml
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI) [effort=high], new session"
AI-Review-Report = "reviews/pull14.md"
```

- The value is one string, the path or link alone. A path starts at the project root, is spelled as git tracks the file (`reviews/pull14.md`, not `./reviews/pull14.md` or an absolute path) and may hold spaces and commas. A link starts with `http://` or `https://`, names a host and has no spaces. It isn't fetched, so it can be a private one. `attest --report` refuses what the check would refuse.
- `AI-Reviewed-by` names the reviewing models only. An item there with a slash or the suffix of a document (`.md`, `.pdf`, …) fails the check, which says to use `AI-Review-Report`. So a model is named without a slash: `Claude Opus 5.5 (Anthropic)`, not `anthropic/claude-opus-5.5`.
- `AI-Reviewed-by` may list several reviewing models, and at A2 and A3 one of them must differ from the models that wrote the change. Put notes after the model's name and a comma, not in an item of their own: without a [ranking](gate.md#the-ranking), such an item reads as a model's name.

Records that landed before 0.59 may give the report as the last item of `AI-Reviewed-by`. They are read as before, and reports show the names as they were written.

## A `self` record and the branch

A `self` entry names the reviewed path and blob. The check before the merge compares the entry with the file at committed `HEAD`. For a CI preview, the verified preview tree must match the topic. A mode change or a symbolic link with the same bytes preserves freshness. Sync with the target first. If that sync changes the reviewed bytes or path, review the file again.

- **Another content** fails, and the check names the file: `reviews/x.toml entry 3 reviewed src/a.py as 1f2e3d4c5b6a, and the change has it as 9a8b7c6d5e4f now: review it again ('aisignoff attest --self src/a.py')`. How the file changed doesn't matter: a push after the review, a fix folded into an earlier commit under the record (`git commit --fixup`, then `git rebase --autosquash`), a rebase or a merge from the base branch that changes the file. A change of whitespace counts too, whatever `ignore-whitespace` says.
- **A file the change doesn't change** fails: the same in the current target and the candidate, or absent from the candidate. The entry reviews nothing of this change. A file the change deletes needs no entry.
- **A file held at A0 by an override** cannot receive a new `self` entry. The writer omits it from an implicit file selection and refuses an explicitly named file under an override.
- **An entry without `path` or `blob`** in a record file the pull request adds fails: `attest --self` writes one entry per file.
- **Nothing else is checked**: not which commit holds the record, nor what comes after it. A push to a file that no entry names, a rebase or a merge from the base branch that leaves the reviewed files as they were, and a force push that changes no content all pass. A file of the change that no entry names has no AI review: its lines are A0.
- **Stacked pull requests.** An entry claims every line the pull request lands in its file. A stacked branch landed into the change brings its record along, and its entries pass where the file is still the content they name, also when the change landed other lines in that file that the stacked branch's reviewer didn't read ([known limitations](limitations.md#reviews-are-declarations)).
- The check before the merge uses committed inputs and requires a clean checkout. `attest --self` refuses a file whose content in the work tree or the index differs from `HEAD`. A symbolic link's content is its target. A submodule supplies no file to review.
- History resolves a `self` entry by its recording commit and origin path: a `self` entry that landed covers every line its landing commit lands in its file, whatever its `blob` says. The `self` entries that landed with 0.37 to 0.40, without `blob` (with a `path`, or without one for every file), count as they did ([known limitations](limitations.md#reviews-are-declarations)).

After a change of a reviewed file, the way on is to review it again and record it: `aisignoff attest --self` replaces the branch's entries of a state of the file that is gone, and removes those of a file the change no longer has, such as the old name of a renamed file ([A further round](#a-further-round)).

`aisignoff guide --role review` prints the brief for an AI reviewer.

## How reviews combine

For each line and each review axis:

1. **The level is the highest** of the owner's and those of the reviews that cover the line. A review never lowers a level.
2. **The findings are anchored at the deepest review.** Of the AI reviews of A1–A3 that gave findings and cover the line, the *anchor* is the last commit that recorded one of the highest level. The line shows the most severe finding of every such review that the anchor or a later commit recorded.
3. **On a tie of levels,** the names shown for the AI review are those of the reviews of that level that the last of their commits recorded: all of them, in the order of their record files' paths and entries (an order of display only). For the human review, they are those of the last covering `[[attestations]]` entry of `SIGNOFF.toml`, by its position in the file (an attestation's before the owner's), whenever each entry was added.

Reviews count in the order they were recorded: a record file by the commit of the default branch that added it (an exact folder move keeps its place), and the records of a change that hasn't landed last. The reviews one commit records share one position. If the commit is the findings anchor, every covered entry in that group that gives findings contributes to the severity. File names affect the display order of tied reviewer names. A change's `self` records are recorded by the commit that lands the change. Before landing, the writer removes stale entries under the rules for a further round. Matching records remain and combine as one group ([A further round](#a-further-round)).

| Reviews of a line, in the order recorded | Result |
|---|---|
| A3 finds `critical`, then A1 finds `none` | **A3, F3**: a shallower review can't clear a finding |
| A2 finds `major`, then A2 finds `none` | **A2, F0**: a review as deep clears it |
| A3 finds `none`, then A1 finds `minor` | **A3, F1**: any later review can raise one |
| The change's `self` record is A2 with `minor`, then a record A1 finds `none` | **A2, F1** |
| Two reviewers of one change, recorded by its landing commit: A2 finds `none`, A1 finds `major` | **A2, F2**: recorded at once, so the findings of both count |
| A new line receives no applicable review with findings | **F-** |

### A further round

A further round of review on the same branch, before the merge, is a new record: after any change of a file it reviewed, the reviewer reviews it again and runs `aisignoff attest --self …` again. It records each file as it is at `HEAD`, and removes, from the record files that the branch adds, the `self` entries that review nothing of the change any more, also another reviewer's: those of the files it records that name another content (a state that is gone), and those of files that the change no longer has or no longer changes (renamed, deleted, or changed back), whatever files it records. A record file left without entries is deleted. It says what it removed; entries that still match stay. The reports stay too: the new report is a new file. A record that isn't wanted any more is deleted with git if the branch added it. `attest --self` keeps records present at the branch start untouched. It refuses to write on a branch that reconfigures or moves the review folder. Land the change of the folder first.

**Fixing a finding.** After the change has landed, the author fixes it in a change of their own; the new lines show F- until a review with findings covers them. Other covered lines keep the finding. An exact restoration may already have a content review. The next review, at least as deep as the deepest review of those lines (the anchor), attests both commits in one record file, the one with the finding and the fix, and sets the findings of all their lines. Before the merge, on the same branch, the fix changes a reviewed file, and the reviewer reviews it again, the earlier findings included, and records it with `aisignoff attest --self`. The author never clears a finding: that would be a review of their own work.

## Starting fresh

A review isn't a property of a line, as its generation is: it can always be done again. When the AI reviews of a repository are wrong, incomplete or break a rule, start them fresh instead of repairing each:

```toml
[history]
ai-reviews-since = "3f9c2a1e0b7d4c6a8e9f1b2c3d4e5f6a7b8c9d0e"   # a commit of the default branch, by its full hash
```

- Every AI review recorded up to that commit, its own included, counts for nothing: the record files the folder had by then, `self` records included. Their lines are A0 and F-.
- Reviews recorded after it count as always, also fresh records that review older code. Run a fresh review and record it.
- Generation and human review don't change. A record file reset this way covers no line, so a pull request may delete it.
- To work out when review records were recorded, aisignoff starts at that commit's review folder and follows later folder changes. It need not read older `SIGNOFF.toml` versions for this purpose. The configuration at the starting commit and later folder changes must still be readable. To get past an unreadable starting commit, choose a later readable commit; doing so also resets reviews recorded through that later commit. This does not truncate Git history or the history used for generation and human review.
- Like the rest of `SIGNOFF.toml`, it is protected: [Protection](protection.md) reports a pull request that sets it, and the host decides who may land that. Move it forward to start fresh again.
- **A good review among those reset** is recorded again by a review pull request, with its original target and in the original order: a new record file copies its entries, and an entry of a file's content keeps its `blob` and names the file by its path as it is now (the record follows the file from where it is recorded, so the old path could name another file that took it since), an entry of a commit keeps the commit (and the file's name in that commit), and a `self` entry names its landing commit by its full hash (the merge or squash commit that added the record file, `commit = "<hash>"` with the entry's `path`, without `blob`), since a `self` record can't be reused (a review pull request lands no line). Record the reviews in the order they were first recorded, one review pull request after the other where the order matters ([How reviews combine](#how-reviews-combine)). Reviews recorded again count as recorded now, after every review that wasn't reset: so to keep the order of a good review and a later one, the reset goes through the latest review, and every good review is recorded again, the reviews of one commit together in one pull request. A content claim that no longer has a matching first-parent snapshot cannot be recorded again. A reviewer that the gate's ranking no longer has can't be recorded again as it was: the gate judges the review pull request with today's rules. Link the report by URL or copy it into the folder under a new name (the old file is an earlier review's). A review of a whole file recorded again by a commit's hash would cover only the lines that commit landed.

## Records that cover no line

Lines go away: a file is deleted, an attested file is rewritten, a commit's lines are all replaced. A record of them changes no level any more. That is no error: `lint` notes how many records cover no line, and [`aisignoff gc`](commands.md#gc) deletes them, the entries of `SIGNOFF.toml` and the record files whose entries all cover none. git keeps every record, so a report of an older commit still sees them. An entry that names a file or commit that was never in the history is an error.

A reformatting commit owns the lines it touched until it is listed in the ignore-revs file, which can only be done after it has landed: add the hash of the commit that landed the reformatting (its merge or squash commit) in a follow-up pull request or commit. The check before the merge refuses a new entry that names a commit of the branch, since a squash merge leaves that commit behind. In between, the records of those lines cover none. List a reformatting commit in the ignore-revs file before you run `gc`.

## Reverting a reviewed change

A change carries its review: its `self` record and its report. `git revert` of its landing commit (GitHub's *Revert* button) deletes both. The record may go, since it covers no line once its lines are gone; the report may not, since the folder keeps every review as it was recorded, and the check before the merge fails the revert. Keep the report in the revert: `git checkout <base> -- reviews/<report>`, and commit it to the revert's branch. The check's message names the file.

## On the default branch directly

A commit made directly on the default branch is a maintainer's act that no check sees. For the records it does what the rules say:

- **Deleting a record file** removes its reviews: its lines fall back to their other reviews. A pull request can delete only a record file that covers no line.
- **Editing a record file in place** keeps the commit that added it: its place in the order of recording, and the commit its `self` entries name, with the entries it holds now. The upgrade steps of [Upgrading](migrating.md) do this; for anything else, record a new review instead.
- **Deleting a record file and adding it again** records it anew, by the commit that adds it again, which its `self` entries then name.
- **A person's wrong `[[attestations]]` entry** in `SIGNOFF.toml` is withdrawn by deleting it there, in such a commit: a pull request can't remove an entry that still covers lines.
