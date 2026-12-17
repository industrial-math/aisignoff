# The check before the merge

A pull request's description declares the lines when it lands. `aisignoff check-pr` checks the description and the proposed files before that. Fetch the target, merge or rebase it into the topic, and run the check in a clean checkout of the topic:

```bash
git fetch origin main
git merge origin/main
aisignoff check-pr --base origin/main --landing-branch main --topic HEAD \
  --declare-from description.md --author "$AUTHOR"
```

- `--base REV` names the current target tip, and `--landing-branch NAME` the branch it is the tip of.
- `--topic REV` names the tip of the pull request's branch. If `HEAD` is a CI merge preview, pass the independently fetched topic here and as `--preview-topic`. See [CI](ci.md#pull-requests).
- `--declare-from FILE` (`-` for standard input) reads the description.
- `--author LOGIN` (required) is the pull request's author, as the host gives it. Human review declared with template boxes is by them, and a bot's pull request has to name its responsible person. Before you open one, give your own login.

The command prints JSON with two results. **Candidate** judges the proposal, under the configuration and the gate that the proposal itself has. Its status is the exit code. **Protection** says whether the proposal changes [protected inputs](protection.md), such as `SIGNOFF.toml` or the gate, which a repository can reserve to maintainers. To read the text of the first one, add `| jq -r .candidate.output`. The [command reference](commands.md#check-pr) lists every key.

The check compares the target with the committed candidate tree and requires clean tracked inputs. `aisignoff lint` and `aisignoff report` show a branch's work without a description. With a hosted merge preview, use the verified preview for landing attribution: a topic may have a different first-parent history from the landing.

## What it checks

- **The description is complete:** generation and human review, with the names they need: the models for G1–G3 and the responsible person. It declares no AI review: an `AI-Review` line other than `A0`, a ticked A1–A3 box, or a filled-in `AI-Reviewed-by`, `AI-Review-Report` or `AI-Review-Findings` line fails, with a message that says where the review goes. A description gives each axis in one form: a level line next to a ticked level box of the same axis fails, also where the two agree (after the merge the boxes' human review names the commit's author, so whether they agree can change), and an `Assisted-by` or `Reviewed-by` line without its level wouldn't be read ([the grammar](contract.md#43-commit-messages-and-pull-request-descriptions)).
- **The change's own AI review is its `self` records:** record files the reviewer adds to the branch, every entry `commit = "self"` with the `path` of one file and its `blob`, the content that was reviewed (`aisignoff attest --self` writes one entry per file), with the report. Each gives its findings (`none` or a severity, a review may give each file its own: `attest --finding`), and A2 and A3 their report in [`AI-Review-Report`](reviews.md#the-report-of-a-review): a link or a regular file the pull request's commits add or modify. Any severity passes: a finding is recorded, never a threshold. A change that adds a record of anything else (a commit's hash, a file's content) fails: that review goes into a pull request of its own, which in turn may not use `self`. A landing path without a `self` record contributes A0 to the whole-change AI review.
- **Each review names the content that lands.** The committed file at `HEAD` must match the blob in the entry. Freshness compares bytes, so a mode change or a link with the same bytes preserves it. A reviewed file whose content or path changes needs a new review. An entry without a path and blob, an entry for an untouched file, and a new `self` entry for a file held at A0 by an override all fail. See [A `self` record and the branch](reviews.md#a-self-record-and-the-branch).
- **The topic contains the current target.** A merge or a rebase satisfies this requirement. If the target moves, take it in and check again. A CI preview with old parents, unexpected parents or a different tree must be refreshed. Where a sync changes the reviewed bytes, record a fresh review after the sync.
- **Several reviews:** a pull request may record several reviews, also of the same files: they combine as [How reviews combine](reviews.md#how-reviews-combine) says.
- **It meets the rules:** the [built-in rules](levels.md#what-a-valid-declaration-needs), and those of the proposal's [gate](gate.md): which models may write each path, which reviews and reviewers it needs, its minimum levels. Each line the change lands is judged with the rules of its own path, so the last rule that matches a file counts; the description as a whole is judged with the rules for `**` when there are no landing lines or edited overrides ([The rules](gate.md#the-rules)).
- **No branch commit claims more:** a commit of the branch that says a higher `AI-Generation` than the description fails the check. The description declares the highest generation of everything that lands.
- **Protected changes are reported, not refused.** A change of `SIGNOFF.toml`, the gate file, ignore-revs entries or the host's workflows gives Protection `1` and leaves Candidate alone. Whether it may land is for the host's rules to say. See [Protection](protection.md).
- **Records are add-only:** a pull request can't remove or move a `[[commits]]` or `[[attestations]]` entry that still covers lines, or modify, delete or rename a file of the [review folder](reviews.md#the-review-folder). It may delete records that cover no line. The add-only check compares the target and candidate trees. It also checks both folder paths during a reconfiguration. A revert of a reviewed change deletes its record, which may go, and its report, which may not: keep the report in the revert (`git checkout <base> -- reviews/<report>`), as the check's message says ([Reverting a reviewed change](reviews.md#reverting-a-reviewed-change)).
- **A changed policy must be usable.** Changes to scope, mode, attribution, the review folder or the gate can come with other changes. The proposed gate file and any organisation default it inherits must be usable, also when the change adopts history. Folder moves use an empty, separate destination and keep each file's relative path, type, mode and bytes in the setting change's commit. See [The review folder](reviews.md#the-review-folder).
- **Annotation changes are judged by what they declare:** every file that `SIGNOFF.toml` declares differently after the change is checked with the gate's rules for its path, on generation and human review. A `[[commits]]` correction is checked on the axes it sets, with the rules of the files its commit's lines are in.

The gate's rules are those of the proposal. One that loosens them is judged by the looser rules, and Protection reports it. The gate's line by line judgement reads what the change declares: the description's generation and human review, and the change's own `self` reviews (a review recorded earlier of the same content counts in the record after the merge, not at the gate). If the gate file can't be used, Candidate fails, and a pull request can repair it ([The gate](gate.md)).

## Kinds of pull requests

- **A review** adds files to the review folder and may delete eligible record files there. A change that only performs such deletions has the same declaration exemption. Every added record is checked for findings, evidence where required, and the gate’s reviewer rules.
- **A change to `SIGNOFF.toml` alone** has no lines to declare (aisignoff never declares `SIGNOFF.toml` itself), but its description still declares the change, and must be complete: that is the person's signoff of it.
- **A pull request opened by a bot** (a login ending in `[bot]`) names its responsible human on a line `Responsible person: @login`. That person is the human review's: with ticked boxes by themselves, with "Key: value" lines `Reviewed-by` must name their login, as `@login` or a word of its own (`Jane Doe (jane)`), since it lands as written. A `Reviewed-by` that names a bot fails. A review needs the line too when a bot opens it, although it declares nothing else.
- **In static mode** (no `[history]`) there is no gate: the description is checked against the built-in rules, and the topic must contain the current target. Protection applies only if one side uses history. **When neither target nor candidate has `SIGNOFF.toml`**, the check validates the description alone.

## In CI

Run the [workflow](ci.md#pull-requests) on every pull request, and again when the target, topic or description changes. For labels and summaries, `candidate.report` in the result has the levels the change would land with.

### Stacked pull requests

A pull request into another topic has no declaration to land, so check only those into the default branch (on GitHub, `branches: [main]` under `pull_request`). When the lower pull request lands, retarget the next one to the default branch, sync its tip and run the check again. Plan for one sync push per remaining tip when its turn comes, plus any syncs needed for later target advances. After a squash, restack just the remaining work on the default branch. Merging the target without restacking may leave the lower commits in the checked range for the generation floor. Record fresh reviews only for files whose reviewed content or path changed.

## Merge queues

Add `merge_group:` to the workflow's triggers. A merge queue checks out the commit that will land, with its final message. On GitHub Actions, aisignoff recognises a queue's run by its ref (`gh-readonly-queue/…`) and reads `HEAD` as landed, so `aisignoff lint` checks what the queue will land. Elsewhere, pass `--landed`. `check-pr` refuses a queue's run: the queue doesn't replace the check of the pull request. This last check needs no description: it catches a description that declares something invalid. A description left empty fails it only with `undeclared = "error"` or `require-trailers-since`; otherwise its lines take the annotations, as any commit that declares nothing.
