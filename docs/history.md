# How a line gets its levels

This page explains where the levels of a line come from in history mode: which commit declares it, how a commit message or a pull request description declares, and what happens to lines that haven't landed yet. Read it to understand a report, or before you set up a repository's merge settings. The rules are part of the [1.0 contract](contract.md#5-how-a-line-is-resolved).

History mode is on when `SIGNOFF.toml` has a `[history]` table:

```toml
[history]
enabled = true
```

aisignoff then works out every line from git's history on each run. Nothing is stored per line.

## One owner per line

Every line has **one owner**: the commit that landed it on the default branch, as `git blame --first-parent` finds it. That is either a commit made on the default branch directly, or the merge or squash commit of a pull request.

- **The owner declares the generation and the human review** of the line, with its message. For a pull request, that message is its description.
- **The owner declares no AI review.** The line's AI review is A0 until a record of the review folder raises it ([Reviews](reviews.md)).
- **Nothing else declares the line.** The commits inside a merged pull request declare nothing. Later, a person's [correction](#correcting-a-commit) can replace the owner's generation or human review, and [reviews](reviews.md) can raise the review levels.
- **A changed line has a new owner,** with that commit's levels. Generation follows the line: it changes only when the line changes.
- **A line whose owner declares nothing** takes the [annotation](files.md#annotations) of its file. That covers the history before aisignoff, and a quick push without a declaration. [`undeclared = "error"`](#commits-that-declare-nothing) makes such a line an error instead.

A pull request lands as a merge commit or a squash commit. Both give the same levels when they land the same tree with the same description on the same first parent. Don't land pull requests by rebase: each commit of the branch would then own its lines, and the description would declare nothing.

## Declaring a commit

A commit message, or a pull request description, declares with key lines:

```text
Add the folder report

AI-Generation: G3
Assisted-by: Claude Opus 6 (Anthropic) [effort=high]
Human-Review: H1
Reviewed-by: Jane Doe
```

- **Where:** anywhere in the body, at the start of a line. The subject line doesn't count, nor do code blocks and HTML comments, so a message can quote an example. As on GitHub, a line indented by four spaces is code, and a code block or comment that is never closed hides the rest of the message.
- **Keys and levels:** keys are matched without regard to case, levels exactly: `G3` is a level, `g3` is an invalid one. The value is read without the spaces and tabs around it.
- **Both axes or none:** a message that declares one of generation and human review but not the other is an error, unless a review gives the missing one. A level line without a value (`Human-Review:`) declares nothing, and a names line on its own declares nothing.
- **Names:** `Assisted-by` and `Reviewed-by` may be repeated; each line is one name.
- **Conflicts:** the same key with two different levels is an error.
- **No AI review:** a message's AI review is A0. `AI-Review`, `AI-Reviewed-by`, `AI-Review-Report` and `AI-Review-Findings` lines aren't read in history. Before the merge, any of them that is filled in, except `AI-Review: A0`, is an error of the description, which says where an AI review goes; an empty one is ignored.

The exact grammar is in the [contract, section 4.3](contract.md#43-commit-messages-and-pull-request-descriptions).

## Pull request descriptions

A pull request's description lands in git as the message of its merge or squash commit, when the host is set to use it ([Quick start](getting-started.md#3-configure-github)). It can declare with key lines, or with the boxes of a pull request template:

```markdown
- [x] **G3** AI-autonomous: an agent produced it largely end to end
- [x] **Claude Opus 6** (Anthropic) [effort=high]
- [ ] **Other:**
- [x] **H0** I checked the result as a whole
- [x] **H1** I ran the tests or reproduced the key results myself
```

| Axis | Level | Names |
|---|---|---|
| Generation | the ticked `**G…**` box; two ticked are an error | the ticked model boxes between the G and the H boxes, and the text after a ticked `**Other:**` |
| Human review | the highest ticked `**H…**` box | the pull request's author; for a pull request a bot opened, its responsible person |

- **A template left as it is declares nothing:** G or H boxes of which none is ticked give no level.
- **One form per axis:** before the merge, a description that gives an axis both as ticked boxes and as a key line is an error, also where the two agree. So is an `Assisted-by` or `Reviewed-by` line next to ticked boxes without the level line of its axis.
- **A boxes:** an older template's `**A0**` to `**A3**` boxes declare nothing. Before the merge, a ticked A1, A2 or A3 box is an error.
- **The author of the boxes:** before the merge, the human review of ticked boxes is by the author that `check-pr --author` gives. In history, it is by the author of the landing commit. On GitHub, a merge commit's author is whoever clicked *Merge*. If that wasn't the reviewer, declare with key lines, or [correct](#correcting-a-commit) the commit after the merge.
- **A bot's pull request** (an author whose login ends in `[bot]`) names the person who answers for it on a line of its own:

    ```text
    Responsible person: @jdoe
    ```

    Ticked H boxes are then by that person. With key lines, a `Reviewed-by` line must hold the login as a word of its own (`Jane Doe (jdoe)` or `@jdoe`). A `Reviewed-by` that names a bot is an error in every description.

`aisignoff pr-body` prints the repository's template, or its organisation's, to fill in, and `aisignoff template` writes one with a box for each model of the gate's ranking. [Declare a pull request](pull-requests.md) has the steps and what the check before the merge judges.

## Commits that declare nothing

By default (`undeclared = "baseline"`), the lines of a commit that declares nothing take the annotation of their file. Two settings of `[history]` make a declaration required instead:

- `undeclared = "error"`: every commit that lands lines on the default branch must declare them.
- `require-trailers-since = "<full hash>"`: every commit after that one must declare its lines.

Both catch a forgotten template or a wrong merge setting. `lint` also notes landed commits that look like pull requests ("Merge pull request #12", "… (#12)") or reverts and declare nothing. A note never fails, not even `lint --strict`.

A revert owns the lines it restores, so declare it with the levels of what it restores.

## Correcting a commit

The history of the default branch isn't rewritten. A missing or wrong declaration of a landed commit is corrected in `SIGNOFF.toml` instead, with a `[[commits]]` entry:

```toml
[[commits]]
commit = "6686c01ab3f2e4d5c7a8b9e0f1d2c3b4a5968778"   # the full hash
Human-Review = "H2"
Reviewed-by = "Jane Doe"
```

- **The owner only:** the entry names a commit of the default branch's first-parent history. For a pull request, that is its merge or squash commit. An entry for a commit inside a pull request is an error.
- **Generation and human review only,** as whole axes: an entry gives at least one level, and a name only with its level. It replaces those axes of the commit's message, for every line the commit owns. The last entry that gives an axis counts.
- **Never the AI review:** a commit declares none, so neither does its entry. An AI review is recorded in the review folder.
- **Conflicts in the message:** where key lines and ticked boxes give an axis differently, that axis is in error until an entry gives it. An entry settles only the axes it gives.
- **A person's word:** a correction changes what a person declared. An agent that finds a wrong declaration tells a person.

[Fix mistakes](fixing.md#a-landed-commit-declares-the-wrong-levels) has the steps, with `aisignoff correct`.

## Lines that haven't landed yet

A branch has lines that no commit of the default branch owns yet. The commands estimate them:

- **`lint`, `report` and `diff`** compare with the newest commit of the default branch that `HEAD` contains (with `--base`, with its merge base). Where the branch's commit that wrote a line is no merge and declares a generation, the line shows it, and its reviews are missing unless a record gives them. Any other such line shows the annotation of its file. These lines are *advisory*: they fail nothing, not even `lint --strict`.
- **`check-pr` and `diff --declare-from DESCRIPTION`** take the description as the declaration of the change, and show the levels its lines would land with. `check-pr` compares the current target with the committed candidate ([Declare a pull request](pull-requests.md)).
- **`--landed`** takes `HEAD` as landed: a commit of the default branch, or one that lands on it exactly as it is, such as a merge queue's commit or a release built from the default branch. On GitHub Actions, a merge queue's run is recognised by itself.

These are estimates. The landed result is the record, and it can differ where git pairs heavily edited renames differently, or where the merge commit has another author than the check assumed ([known limitations](limitations.md#the-check-before-the-merge-is-a-preview)).

## Details

- **The default branch** is `origin`'s default branch, else the one the CI's event names, else `main` or `master`. Set `[history] default-branch` where that guess is wrong.
- **The whole history is needed.** In a shallow clone, every command that works out lines stops with exit code `2`. In CI, fetch with `fetch-depth: 0`.
- **Whitespace-only changes** keep a text line's owner (`git blame -w`). Where indentation has meaning, set `ignore-whitespace = false`.
- **Reformatting commits** would own every line they touch. List them in the ignore-revs file (`.git-blame-ignore-revs`, or `ignore-revs-file`), and git gives their lines back to the commits before them where it can pair them. A line that the reformatting added stays with it. An entry names the commit that landed the reformatting, so it goes into a follow-up after the merge ([Fix mistakes](fixing.md#a-reformatting-owns-lines-it-didnt-write)).
- **Units:** a binary file, an empty file and a symbolic link count as one line, owned by the commit that last changed their bytes. The ignore-revs file and `ignore-whitespace` don't apply to them. A text file after a binary version of it follows git's line diff.
- **Moved lines** belong to the commit that moved them between files, unless git pairs the move as a rename. Git decides which origins survive a rename or a copy ([known limitations](limitations.md#reviews-are-declarations)).
- **Pull requests into another branch** declare nothing: the pull request that lands their lines on the default branch does. In a stack of pull requests merged into each other, the description of the one that lands on the default branch declares everything.
- **Outside a git work tree,** history mode falls back to the annotations, with a warning, and the results are marked like static mode's.
