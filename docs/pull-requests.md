# The check before the merge

A pull request's lines haven't landed yet: its description will declare them when it lands. `aisignoff lint --declare-from` reads the description now, exactly as the merge or squash commit's message will be read, and checks the pull request as a whole. The levels it shows are the levels the lines will have after the merge.

```bash
aisignoff lint --declare-from description.md --author "$AUTHOR" --base origin/main
```

- `--declare-from FILE` (`-` for standard input): the pull request's description.
- `--author LOGIN`: the pull request's author, whose human review a ticked template is.
- `--base BRANCH`: the branch the pull request goes into (in a GitHub Actions run of the merge preview, `HEAD^1`). A pull request into another branch than the default one declares nothing, so its description isn't checked.

The [example workflows](ci.md#example-workflows) run it on every pull request, again when its description is edited.

## What it checks

- **The description is complete:** generation and human review, with the names they need: the models for G1–G3 and the responsible person. It declares no AI review: an `AI-Review` line other than `A0`, a ticked A1–A3 box, or a filled-in `AI-Reviewed-by` or `AI-Review-Findings` line fails, with a message that says where the review goes. A description gives each axis in one form: a level line next to a ticked level box of the same axis fails, also where the two agree (after the merge the boxes' human review names the commit's author, so whether they agree can change), and an `Assisted-by` or `Reviewed-by` line without its level wouldn't be read ([the grammar](contract.md#43-commit-messages-and-pull-request-descriptions)).
- **The change's own AI review is its `self` records:** record files the reviewer adds to the branch, every entry `commit = "self"` with the `path` of one file and its `blob`, the content that was reviewed (`aisignoff attest --self` writes one entry per file), with the report. Each gives its findings (`none` or a severity, a review may give each file its own: `attest --finding`), and A2 and A3 their report: a link, or a file the pull request's commits add or modify. Any severity passes: a finding is recorded, never a threshold. A change that adds a record of anything else (a commit's hash, a file's content) fails: that review goes into a pull request of its own, which in turn may not use `self`. Without a `self` record, the change's AI review is A0.
- **Each review is of the content the branch has:** the file of each `self` entry, at the change's tip (in a CI run of the merge preview, the branch's head), is the content the entry names. Freshness compares bytes. A file mode change or a regular file made into a symbolic link with the same bytes keeps the assertion true. A clean merge with the default branch at landing isn't compared: what it adds is git's. A change of a reviewed file after the review fails and names the file, however it came: a later push, a fix folded in under the record, a rebase or a merge from the base branch that changes the file. The file is reviewed again and recorded with `aisignoff attest --self`, which replaces the branch's entries of the old content. An entry of a file the change doesn't change, and an entry without `path` or `blob`, fail too. Nothing else is checked: where the record is committed, and what comes after it, don't matter ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)). A file of the change without an entry has no AI review (A0).
- **The default branch is taken in where both touch a file:** a change that edits (modifies, deletes or renames) a file that the default branch renamed or deleted since the change started fails, whether or not a review names it: git would land the edit under the new name, or not at all. So does a change of a protected file (the gate file, the ignore-revs file, `SIGNOFF.toml` when it alters a protected setting) that the default branch changed too since: the check validates the file the change leaves, which a merge of the two wouldn't be. Take the default branch in (a merge or a rebase) and check again; a file reviewed under its old name is then recorded again under its name there (`aisignoff attest --self`). Renames aren't followed. Where the two don't touch the same file, nothing is asked.
- **Several reviews:** a pull request may record several reviews, also of the same files: they combine as [How reviews combine](reviews.md#how-reviews-combine) says.
- **It meets the rules:** the [built-in rules](levels.md#what-a-valid-declaration-needs), and the [gate's](gate.md): which models may write each path, which reviews and reviewers it needs, its minimum levels. Each line the change lands is judged with the rules of its own path, so the last rule that matches a file counts; the description as a whole is judged with the rules for `**` only when the change lands no line ([The rules](gate.md#the-rules)).
- **No branch commit claims more:** a commit of the branch that says a higher `AI-Generation` than the description fails the check. The description declares the highest generation of everything that lands.
- **The protected settings stay:** a change to `exclude`, `[history]`, `[review] dir` or which annotations have `precedence = "override"` in `SIGNOFF.toml`, its removal, a change to the entries of the ignore-revs file, or a change that adds, changes or deletes the gate file (`.github/aisignoff-gate.toml`) fails. Maintainers commit such changes to the default branch directly, or the workflow passes `--allow-protected-change` for pull requests it trusts; `lint` then notes what the change alters, and still judges a file the change edits and takes out of the check (excludes, or puts under an override) with its path's rules against the description. Otherwise the flag trusts the pull request: a change to `[history]` (such as `ignore-whitespace`) or to the ignore-revs file applies to its own check too. With the flag, a change of the gate file is still judged by the default branch's rules, and fails when the file it leaves can't be used ([The gate](gate.md)). A repository's first `SIGNOFF.toml` is no change.
- **Records are add-only:** a pull request can't remove or move a `[[commits]]` or `[[attestations]]` entry that still covers lines, or modify, delete or rename a file of the [review folder](reviews.md#the-review-folder). It may delete records that cover no line. The add-only check uses the base branch's current review folder on the branch and in the merge preview. A revert of a reviewed change deletes its record, which may go, and its report, which may not: keep the report in the revert (`git checkout <base> -- reviews/<report>`), as the check's message says ([Reverting a reviewed change](reviews.md#reverting-a-reviewed-change)).
- **Review-folder maintenance travels alone.** A pull request that moves, disables or re-enables the folder or switches from static mode to history may change `SIGNOFF.toml` and carry the exact moves of the folder's files. A move uses an empty, separate destination and keeps each file's relative path, type, mode and bytes in the same commit that changes `[review] dir`. `attest --self` refuses this maintenance. See [The review folder](reviews.md#the-review-folder).
- **Annotation changes are judged by what they declare:** every file that `SIGNOFF.toml` declares differently after the change is checked with the gate's rules for its path, on generation and human review. A `[[commits]]` correction is checked on the axes it sets, with the rules of the files its commit's lines are in.

The gate's rules are those of the branch the pull request goes into, as it is now, never the pull request's own. The gate's line by line judgement reads what the change declares: the description's generation and human review, and the change's own `self` reviews (a review recorded earlier of the same content counts in the record after the merge, not at the gate). If the branch's gate rules can't be used, the check stops for every pull request (exit code `2`) until a commit to the default branch repairs them ([The gate](gate.md)).

## Kinds of pull requests

- **A review** only adds files to the review folder. It needs no declaration; every record it adds is checked: findings, report, and the gate's rules for its reviewer.
- **A change to `SIGNOFF.toml` alone** has no lines to declare (aisignoff never declares `SIGNOFF.toml` itself), but its description still declares the change, and must be complete: that is the person's signoff of it.
- **A pull request opened by a bot** (a login ending in `[bot]`) names its responsible human on a line `Responsible person: @login`. That person is the human review's: with ticked boxes by themselves, with "Key: value" lines `Reviewed-by` must name their login, as `@login` or a word of its own (`Jane Doe (jane)`), since it lands as written. A `Reviewed-by` that names a bot fails.
- **In static mode** (no `[history]`) there is no gate: the description is checked against the built-in rules, the protected settings stay protected, and the default branch is taken in where both touch a file. **Without `SIGNOFF.toml`**, only the description is checked, so one workflow serves repositories that declare nothing yet.

## In CI

```yaml
on:
  pull_request:
    types: [opened, edited, synchronize, reopened]   # again when the description is edited

# … in the job, after a checkout with fetch-depth: 0:
      - name: Check the pull request's declaration
        if: github.event_name == 'pull_request'
        env:
          DESCRIPTION: ${{ github.event.pull_request.body }}
          AUTHOR: ${{ github.event.pull_request.user.login }}
          GH_TOKEN: ${{ github.token }}   # the gate reads the organisation's default
        run: |
          printf '%s\n' "$DESCRIPTION" > "$RUNNER_TEMP/description.md"
          aisignoff lint --declare-from "$RUNNER_TEMP/description.md" --author "$AUTHOR" --base HEAD^1
```

Pass the description through an environment variable, never by inserting `${{ … }}` into the script, which would let a description run shell commands. `report --json` with the same options adds `pull_request`: the levels the description declares and its `errors`, for labels and the like.

## Merge queues

Add `merge_group:` to the workflow's triggers. A merge queue checks out the commit that will land, with its final message. On GitHub Actions, aisignoff recognises a queue's run by its ref (`gh-readonly-queue/…`) and reads `HEAD` as landed, so one workflow command serves both runs: in the queue's run, a description given with `--declare-from` is checked on its own but not applied to the lines, and a note says so. Elsewhere, pass `--landed`. This last check needs no description: it catches a description that declares something invalid. A description left empty fails it only with `undeclared = "error"` or `require-trailers-since`; otherwise its lines take the annotations, as any commit that declares nothing.
