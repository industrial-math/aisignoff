# Fix mistakes

This page is for the maintainer of a repository in history mode who finds a mistake in its record: a wrong declaration, a wrong review, a record that no longer fits. The history of the default branch is never rewritten. Each fix below adds to it, and says who may make it. [How a line gets its levels](history.md) and [Reviews](reviews.md) explain the rules behind the fixes.

| Mistake | Fix | Who |
|---|---|---|
| [A landed commit declares the wrong levels, or none](#a-landed-commit-declares-the-wrong-levels) | a `[[commits]]` entry: `aisignoff correct` | a person |
| [The merge box held an older description](#the-merge-box-held-an-older-description) | a `[[commits]]` entry: `aisignoff correct` | a person |
| [A person's review entry is wrong](#a-persons-review-entry-is-wrong) | delete it on the default branch directly | a maintainer |
| [A landed AI review is wrong](#a-landed-ai-review-is-wrong) | start fresh: `[history] ai-reviews-since`, and record the good reviews again | a maintainer |
| [A `self` record no longer matches its file](#a-self-record-no-longer-matches-its-file) | review the file again: `aisignoff attest --self` | the reviewer |
| [A record file isn't valid](#a-record-file-isnt-valid) | delete it, and record the review again | anyone, by pull request |
| [Revert a reviewed change](#revert-a-reviewed-change) | keep the report in the revert | the author |
| [Records cover no line](#records-cover-no-line) | `aisignoff gc` | anyone, by pull request |
| [A reformatting owns lines it didn't write](#a-reformatting-owns-lines-it-didnt-write) | list it in the ignore-revs file, in a follow-up | a maintainer |

Changes of `SIGNOFF.toml` and the ignore-revs file are protected: [Protection](protection.md) reports a pull request that makes one, and the host decides who may land it.

## A landed commit declares the wrong levels

A commit of the default branch declares a wrong generation or human review, or none: a pull request landed with an empty template, a merge commit's ticked boxes name the person who clicked *Merge*, or a pull request landed by rebase, so that each of its commits owns its lines.

1. Find the commit that owns the lines: for a pull request its merge or squash commit. `aisignoff report --files` shows the owner of each file's lines, `git blame --first-parent` that of a line.
2. Write the correction, giving only the axes that are wrong:

    ```bash
    aisignoff correct 6686c01 -H H2 --reviewed-by "Jane Doe"
    aisignoff correct 6686c01 -g G2 --assisted-by "Claude Opus 5.5 (Anthropic)"
    ```

    Each call adds a `[[commits]]` entry to `SIGNOFF.toml` with the commit's full hash. It refuses a commit that isn't on the default branch's first-parent history, such as a commit inside a pull request.

3. Run `aisignoff lint`, and land the change in a pull request.

A correction is a person's word: an agent that finds a wrong declaration tells a person and proposes the correction. It never changes the AI review, which only records give ([Correcting a commit](history.md#correcting-a-commit)).

To catch the mistake next time, set `undeclared = "error"` or `require-trailers-since` in `[history]` ([Commits that declare nothing](history.md#commits-that-declare-nothing)).

## The merge box held an older description

On GitHub, the message of a merge or squash commit is the text in the merge box when someone clicks *Merge*, not the description at that moment. The box can hold an older text than the description: after an edit of the description, such as ticking the human review box, the check before the merge reads the new description and passes, while the box still has the earlier one. A page that has been open for a long time can also save an older description over a newer one when you edit it.

What landed is what counts ([How a line gets its levels](history.md)), so the commit declares what the old text said. On the default branch it looks like this:

- `lint` fails on the lines of the pull request's merge or squash commit, for example with `commit 1a2b3c4 (Add the solver (#92)) declares levels, but no Human-Review (nor does an attestation)`;
- the commit's message has the template with the H boxes unticked;
- `lint` adds a note that the message may be older than the description, with the `aisignoff correct` command to use.

To repair it, the person who did the review corrects the commit, as for any [landed commit that declares the wrong levels](#a-landed-commit-declares-the-wrong-levels):

```bash
aisignoff correct 1a2b3c4 -H H2 --reviewed-by "Jane Doe"
aisignoff lint
```

`correct` adds a `[[commits]]` entry to `SIGNOFF.toml` ([`correct`](commands.md#correct)). Land it in a normal pull request.

To avoid it, reload the pull request page after you edit the description, and read the message in the merge box before you merge. Or merge with the description as GitHub has it, through a file:

```bash
N=92
gh pr view "$N" --json body -q .body > description.md
gh pr merge "$N" --squash --subject "$(gh pr view "$N" --json title -q .title) (#$N)" --body-file description.md
```

For a merge commit, use `--merge` instead of `--squash`. Auto-merge with the default message set to **Pull request title and description** ([Quick start](getting-started.md#3-configure-github)) also avoids the box.

## A person's review entry is wrong

A pull request can't remove an `[[attestations]]` entry of `SIGNOFF.toml` while it covers lines. A maintainer withdraws it with a commit made on the default branch directly, which deletes the entry. Its lines fall back to their other reviews. Then record the right review, if there is one ([Record a person's review](record-a-review.md#record-a-persons-review)).

## A landed AI review is wrong

A record file that has landed is never edited. A wrong AI review, or one that breaks a rule, is cleared by starting the AI reviews fresh, up to a commit ([Starting fresh](reviews.md#starting-fresh)):

1. **Choose the commit.** Every AI review recorded up to and including it is reset. Take the commit that recorded the wrong review, or a later one. To keep the order between the good reviews that you will record again and later ones, take the commit of the latest review.
2. **Set it** in a pull request:

    ```toml
    [history]
    enabled = true
    ai-reviews-since = "3f9c2a1e0b7d4c6a8e9f1b2c3d4e5f6a7b8c9d0e"   # full hash
    ```

    The lines of the reset reviews are A0 and F- until a later review covers them. If AIsignoff can't read the configuration at that commit, choose a later commit whose configuration it can read.

3. **Record the good reviews again**, in review pull requests. Copy each entry into a new record file, with its original target:
    - an entry of a file's content keeps its `blob`, and names the file by its path today;
    - an entry of a commit keeps the commit, and the file's name in that commit;
    - a `self` entry becomes an entry of its landing commit: `commit = "<full hash of the merge or squash commit>"` with its `path`, without `blob`.

    Keep the original order: one review pull request for each commit that recorded reviews, in the order they landed, with the reviews of one commit together. Link the report by URL, or copy it under a new name. The gate judges these pull requests by today's rules, so a reviewer that the ranking no longer has can't be recorded again as it was, and a file's content that no longer has a matching snapshot can't be either.

4. **Clean up.** The reset record files cover no line. [`aisignoff gc`](#records-cover-no-line) can delete them.

To start fresh again later, move `ai-reviews-since` forward.

## A `self` record no longer matches its file

Before the merge, the check fails when a file changed after its review: `reviews/x.toml entry 3 reviewed src/a.py as 1f2e3d4c5b6a, and the change has it as 9a8b7c6d5e4f now: review it again ('aisignoff attest --self src/a.py')`. The reviewer reviews the file again and records it with `aisignoff attest --self`, which also removes the stale entries ([After a change of a reviewed file](record-a-review.md#after-a-change-of-a-reviewed-file)). The author never edits a record.

## A record file isn't valid

A record file that isn't valid TOML, has an unknown key or an abbreviated hash stops every command that works out lines, with exit code `2` and the file's name. A pull request may delete it, also after it landed: an invalid file is an exception to the folder's add-only rule. Record the review again in a new file.

## Revert a reviewed change

`git revert` of a reviewed change's landing commit deletes its record and its report. The record may go, since it covers no line once the lines are gone. The report may not: the check before the merge fails the revert and names the report. Keep it in the revert:

```bash
git revert -m 1 <merge commit>                 # or: git revert <squash commit>
git checkout <merge commit> -- reviews/pull14.md
git commit -m "Keep the review report of the reverted change"
```

Declare the revert with the levels of what it restores: it owns the lines it brings back.

## Records cover no line

Records of lines that have gone (a deleted file, a rewritten one, reset reviews) change no level. `lint` notes how many there are. To delete them:

```bash
aisignoff gc --dry-run   # list them
aisignoff gc             # delete them
```

`gc` deletes the entries of `SIGNOFF.toml` and the record files of the review folder whose entries all cover no line, and keeps everything else. A content review that covers nothing today counts again if its exact content comes back in the same file; keep it if that should give credit. Land the result in a pull request. Before you run it, list any reformatting in the ignore-revs file (next section), or `gc` deletes the records of the lines the reformatting took over.

## A reformatting owns lines it didn't write

A commit that reformats code owns every line it touched, with its own levels. git gives those lines back to the commits before it when the commit is listed in the ignore-revs file, `.git-blame-ignore-revs`:

1. Land the reformatting as usual.
2. In a follow-up pull request, or a commit on the default branch, add the full hash of the commit that landed it (the merge or squash commit) to the ignore-revs file. A commit of the pull request's branch is refused: after a squash merge, it isn't on the default branch.

A line that the reformatting added stays with it, and so do binary files and other units. The ignore-revs file is protected: Protection reports the follow-up.
