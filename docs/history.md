# How a line gets its levels

With `[history]` in `SIGNOFF.toml`, aisignoff works out every line from git's history on each run. The rules are part of the [1.0 contract](contract.md#5-how-a-line-is-resolved), and the [conformance corpus](contract.md#3-fixes-that-change-levels) pins examples of each.

```toml
[history]
enabled = true
```

## One owner per line

Every line has **one owner**: the commit that landed it on the default branch, as `git blame --first-parent` finds it. That is a commit made on the default branch directly, or the merge or squash commit of a pull request.

- **The owner declares the line**, with its message: generation, human review and AI review. For a pull request that message is its description, so a pull request declares exactly the lines it changed: the diff its reviewer saw, whether it lands as a merge or a squash commit.
- **Nothing else declares it.** The commits inside a merged pull request declare nothing. Later, only a person's [correction](#correcting-a-commit) in `SIGNOFF.toml` changes the owner's generation or human review, and only [reviews](reviews.md) raise its reviews.
- **A changed line has a new owner,** with that commit's levels and no review until one covers it again. Generation follows the line: it changes only when the line changes.
- **Lines whose owner declares nothing** take the [annotation](files.md) of their file: the history before aisignoff, a quick push. [`undeclared = "error"`](#commits-that-declare-nothing) makes that a failure instead.

Merge and squash give the same levels when they land the same tree with the same description and the same reviews apply ([contract 2.6](contract.md#2-what-a-result-depends-on)). Don't land pull requests by rebase: each commit of the branch would own its lines, and the description would declare nothing.

## Declaring a commit

A commit message, or a pull request description, declares with "Key: value" lines:

```
Add the folder report

AI-Generation: G3
Assisted-by: Claude Opus 6 (Anthropic) [effort=high]
Human-Review: H1
Reviewed-by: Jane Doe
AI-Review: A0
```

- **Anywhere in the body**, at the start of a line; not the subject line, and not in code blocks or HTML comments, so a message can quote an example. As on GitHub, a line indented by four spaces is code, and a code block or comment that is never closed hides the rest of the message.
- **Keys** are matched without regard to case, **levels** exactly (`G3`; `g3` is invalid). An empty level line (`Human-Review:`) declares nothing.
- **An axis counts when its level is there.** A name on its own (a plain `Reviewed-by:` trailer) declares nothing. Two different levels for one key are an error.
- **An owner declares all three axes or none.** A message that gives some but not all is an error, not the annotation, unless a review gives the missing axis.
- **`AI-Review-Findings:`** goes with an AI review of A1–A3: the most severe problem it found in the change, or `none` ([Findings](levels.md#findings-f0-to-f3)).

The exact grammar is in the [contract, section 4.3](contract.md#43-commit-messages-and-pull-request-descriptions).

## Pull request descriptions

A pull request's description lands in git as the message of its merge or squash commit when GitHub's default commit message is **Pull request title and description** (*Settings → General → Pull Requests*). It can use "Key: value" lines, or the boxes of a pull request template:

```markdown
- [x] **G3** AI-autonomous: an agent produced it largely end to end
- [x] **Claude Opus 6** (Anthropic) [effort=high]
- [ ] **Other:**
- [x] **H0** I checked the result as a whole
- [x] **H1** I ran the tests or reproduced the key results myself
- [ ] **A0** No independent AI review
- [x] **A1** A new AI session, without the generating conversation, checked the final change. Model, if not one of the above:
- [ ] **A2** A different, capable model did that check and committed one review report. Model and report:

AI-Review-Findings: none
```

| Axis | Level | Names |
|---|---|---|
| Generation | the ticked `**G…**` box; more than one is an error | the ticked model boxes between the generation and the human review boxes, and the text after `**Other:**` |
| Human review | the highest ticked `**H…**` box | the pull request's author (`lint --author`), or for a pull request opened by a bot, its `Responsible person: @login` |
| AI review | the highest ticked `**A…**` box, or A0 when none is ticked | the text after the word `Model` and the next colon in that box (`Model:`, `Model and report:`); A1 without it names the models that wrote the change, as a new session |

G or H boxes with none ticked declare nothing; A boxes with none ticked are A0. So a template left as it is declares A0 only, which is an error (a partial declaration), not the annotation. Use one form per description: ticked level boxes next to "Key: value" level lines are an error, and before the merge, so is an `Assisted-by`, `Reviewed-by` or `AI-Reviewed-by` line next to them without the level line of its axis: the boxes declare, and the line isn't read. `aisignoff pr-body` prints the repository's template, with a model's box ticked and its effort filled in (`--model`, `--effort`).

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
- **Never the AI review.** A commit keeps the AI review its message declared; one whose message gave none is A0 once an entry declares it. A later AI review is [recorded in the review folder](reviews.md).
- **The owner only:** for a pull request, its merge or squash commit. An entry for a commit inside a pull request is an error, and `correct` refuses one.
- **Key lines next to ticked boxes.** A message that has both is an error on each axis that both give differently, by level or names (an axis they give alike, or that only one gives, is declared). An entry settles the axes it gives, each on its own: one that gives only the human review leaves a generation the two forms give differently in error. An AI review they give differently stays an error, since no entry gives an AI review; [starting the AI reviews fresh](reviews.md#starting-fresh) at the commit or after it clears it.
- A correction is a person's word. An agent that finds a wrong declaration tells a person.

## Lines that haven't landed yet

On a feature branch, in the merge preview of a pull request's CI run, or with uncommitted changes, some lines aren't on the default branch yet: the diff against the newest commit of the default branch that `HEAD` contains, as GitHub shows a pull request.

- **Without a declaration for the change,** they show what their commits say about generation, with their reviews left to the pull request. Nothing about them fails `lint`.
- **With `--declare-from DESCRIPTION`,** they resolve as they will land, declared by the description. That is [the check before the merge](pull-requests.md): the result before the merge is the result after it, with the exceptions of [contract 2.6](contract.md#2-what-a-result-depends-on).
- **`--landed`** takes `HEAD` as a commit of the default branch, or one that lands on it exactly as it is: a merge queue's commit (recognised by itself on GitHub Actions) or a release built from the default branch.

aisignoff finds the default branch as `origin`'s default branch, else the one GitHub Actions names, else `main` or `master`; set `[history] default-branch` otherwise. CI needs the whole history (`fetch-depth: 0`): in a shallow clone, every command that works out lines stops with exit code `2`.

## Details

- **Whitespace-only changes** keep a line's owner (`git blame -w`). Where indentation has meaning, set `ignore-whitespace = false`.
- **Reformatting commits** would own every line they touch: list them in `.git-blame-ignore-revs`, and their lines go back to the commits before them. `lint` warns about a listed commit that declares levels, is a merge or looks like a pull request.
- **Binary and empty files and symlinks** are one unit, counted as one line, owned by the commit that last changed them (the ignore-revs file doesn't apply to them). A text file after a binary version of it follows git's line diff.
- **Moved lines** belong to the commit that moved them; a renamed file keeps its owners.
- **Pull requests into another branch** declare nothing: the pull request that lands their lines on the default branch does. In a stacked pull request merged into its base, the base's description declares everything.
- **Outside a git work tree,** history mode falls back to the annotations, with a warning (which `lint --strict` fails on), and the results are marked like static mode's.
