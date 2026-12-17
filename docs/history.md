# How a line gets its levels

With `[history]` in `SIGNOFF.toml`, aisignoff works out every line from git's history on each run. The rules are part of the [1.0 contract](contract.md#5-how-a-line-is-resolved), and the [conformance corpus](contract.md#3-fixes-that-change-levels) pins examples of each.

```toml
[history]
enabled = true
```

## One owner per line

Every line has **one owner**: the commit that landed it on the default branch, as `git blame --first-parent` finds it. That is a commit made on the default branch directly, or the merge or squash commit of a pull request.

- **The owner declares the line**, with its message: generation and human review. Its AI review is A0; the review of the change, a [`self` record](reviews.md#what-a-review-covers) its reviewer adds to the pull request (one entry per file, which the check before the merge holds to the content it names), and later reviews raise it. For a pull request that message is its description. A merge and a squash with the same first parent, tree and declaration cover the same lines. A later commit-targeted review names the actual landing hash.
- **Nothing else declares it.** The commits inside a merged pull request declare nothing. Later, only a person's [correction](#correcting-a-commit) in `SIGNOFF.toml` changes the owner's generation or human review, and only [reviews](reviews.md) raise its reviews.
- **A new blame origin has a new owner,** with that commit’s levels. A content review in the same file sequence can still cover the line if its blob is restored. Generation follows the line: it changes only when the line changes.
- **Lines whose owner declares nothing** take the [annotation](files.md) of their file: the history before aisignoff, a quick push. [`undeclared = "error"`](#commits-that-declare-nothing) makes that a failure instead.

Merge and squash give the same levels when they land the same tree with the same description and the same reviews apply ([contract 2.6](contract.md#s2-6)). Don't land pull requests by rebase: each commit of the branch would own its lines, and the description would declare nothing.

## Declaring a commit

A commit message, or a pull request description, declares with "Key: value" lines:

```
Add the folder report

AI-Generation: G3
Assisted-by: Claude Opus 6 (Anthropic) [effort=high]
Human-Review: H1
Reviewed-by: Jane Doe
```

- **Anywhere in the body**, at the start of a line; not the subject line, and not in code blocks or HTML comments, so a message can quote an example. As on GitHub, a line indented by four spaces is code, and a code block or comment that is never closed hides the rest of the message.
- **Keys** are matched without regard to case, **levels** exactly (`G3`; `g3` is invalid). A value is read without the spaces and tabs around it, and nothing else is trimmed: `G3` followed by a no-break space is invalid. An empty level line (`Human-Review:`) declares nothing.
- **An axis counts when its level is there.** A name on its own (a plain `Reviewed-by:` trailer) declares nothing. Two different levels for one key are an error.
- **An owner declares both axes or none.** A message that gives one but not the other is an error, not the annotation, unless a review gives the missing axis.
- **No AI review.** A message's AI review is A0. `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` lines and A boxes aren't read in history (`lint` notes how many landed commits name one: see [To 0.37](migrating.md#to-037)); before the merge, any of them but an A0 is an error of the description. An AI review is recorded in a [record file](reviews.md) of the review folder.

The exact grammar is in the [contract, section 4.3](contract.md#43-commit-messages-and-pull-request-descriptions).

## Pull request descriptions

A pull request's description lands in git as the message of its merge or squash commit when GitHub's default commit message is **Pull request title and description** (*Settings → General → Pull Requests*). It can use "Key: value" lines, or the boxes of a pull request template:

```markdown
- [x] **G3** AI-autonomous: an agent produced it largely end to end
- [x] **Claude Opus 6** (Anthropic) [effort=high]
- [ ] **Other:**
- [x] **H0** I checked the result as a whole
- [x] **H1** I ran the tests or reproduced the key results myself
```

| Axis | Level | Names |
|---|---|---|
| Generation | the ticked `**G…**` box; more than one is an error | the ticked model boxes between the generation and the human review boxes, and the text after `**Other:**` |
| Human review | the highest ticked `**H…**` box | the pull request's author (`check-pr --author`), or for a pull request opened by a bot, its `Responsible person: @login` |

G or H boxes with none ticked declare nothing, so a template left as it is declares nothing. The A boxes of an older template (`**A0**` to `**A3**`) declare nothing either: before the merge, a ticked A1–A3 box is an error, and an A0 box is ignored. Use one form per description: before the merge, a description that gives an axis both as ticked level boxes and as a "Key: value" level line is an error, also where the two agree, since after the merge the boxes' human review names the commit's author, and whether they agree can change then. So is an `Assisted-by` or `Reviewed-by` line next to ticked boxes without the level line of its axis: the boxes declare, and the line isn't read. In a landed message, the two forms are an error only where they differ (below). `aisignoff pr-body` prints the repository's template, with a model's box ticked and its effort filled in (`--model`, `--effort`).

On GitHub, a merge commit's author is whoever clicked *Merge*, not the pull request's author: with ticked boxes, the human review is then theirs. Correct it with `[[commits]]` if that wasn't the reviewer, or use "Key: value" lines.

## Commits that declare nothing

By default (`undeclared = "baseline"`), lines of a commit that declares nothing take the annotation. To require a declaration from every commit that lands lines on the default branch, set `undeclared = "error"` in `[history]`; `require-trailers-since = "<commit hash>"` requires it only from the commits after that one. Both catch a forgotten template or merge setting.

`lint` also notes commits that look like pull requests ("Merge pull request #12", "… (#12)") or reverts and declare nothing. Such notes never fail, not even `lint --strict`. A revert owns the lines it restores, so declare it with the levels of what it restores.

## Correcting a commit

The history of the default branch isn't rewritten, so a missing or wrong declaration is corrected in `SIGNOFF.toml`, with [`aisignoff correct`](commands.md#correct) or by hand:

```toml
[[commits]]
commit = "6686c01ab3f2e4d5c7a8b9e0f1d2c3b4a5968778"   # the full hash (git rev-parse 6686c01)
Human-Review = "H2"          # reviewed after the merge
Reviewed-by = "Jane Doe"
```

- **Generation and human review only,** whole axes: at least one level, and a name only next to its level. It replaces those axes of the commit's message, for every line the commit owns.
- **Never the AI review.** A commit declares no AI review, so neither does its entry: the AI review of its lines is A0 until a record raises it, and an AI review is [recorded in the review folder](reviews.md).
- **The owner only:** for a pull request, its merge or squash commit. An entry for a commit inside a pull request is an error, and `correct` refuses one.
- **Key lines next to ticked boxes.** A message that has both is an error on each axis that both give differently, by level or names (an axis they give alike, or that only one gives, is declared). Two ticked generation boxes stay an error when a key line gives the generation too. An entry settles the axes it gives, each on its own: one that gives only the human review leaves a generation the two forms give differently in error.
- A correction is a person's word. An agent that finds a wrong declaration tells a person.

## Lines that haven't landed yet

Working estimates compare with the newest default-branch commit that `HEAD` contains. The check of a pull request compares the committed candidate with the current target tip after the topic has synced.

- **Without a declaration for the change,** they show what their commits say about generation, with their reviews left to the pull request. Nothing about them fails `lint`.
- **In `check-pr` and `diff --declare-from DESCRIPTION`,** the description supplies the provisional declaration. See [the check before the merge](pull-requests.md) and its conditions for matching the landing result in [contract 2.6](contract.md#s2-6).
- **`--landed`** takes `HEAD` as a commit of the default branch, or one that lands on it exactly as it is: a merge queue's commit (recognised by itself on GitHub Actions) or a release built from the default branch.

aisignoff finds the default branch as `origin`'s default branch, else the one GitHub Actions names, else `main` or `master`; set `[history] default-branch` otherwise. CI needs the whole history (`fetch-depth: 0`): in a shallow clone, every command that works out lines stops with exit code `2`.

## Details

- **Whitespace-only changes** keep a text line's owner (`git blame -w`). Where indentation has meaning, set `ignore-whitespace = false`. A binary file or a symlink has no lines: any change of its bytes counts.
- **Reformatting commits** would own every line they touch: list them in `.git-blame-ignore-revs` [after they have landed](reviews.md#records-that-cover-no-line), and git gives their lines back to the commits before them where it can pair them. A line the commit added stays with it. `lint` warns about a listed commit that declares levels, is a merge or looks like a pull request.
- **Binary and empty files and symlinks** are one unit, counted as one line, owned by the commit that last changed them (the ignore-revs file and `ignore-whitespace` don't apply to them). A text file after a binary version of it follows git's line diff.
- **Moved lines** normally belong to the commit that moved them between files. Git decides which origins survive a rename or copy. See [Duplicate origins](limitations.md#reviews-are-declarations).
- **Pull requests into another branch** declare nothing: the pull request that lands their lines on the default branch does. In a stacked pull request merged into its base, the base's description declares everything. The check needs to [know the default branch](pull-requests.md#the-check-before-the-merge) to tell such a pull request from one into the default branch.
- **Outside a git work tree,** history mode falls back to the annotations, with a warning (which `lint --strict` fails on), and the results are marked like static mode's.
