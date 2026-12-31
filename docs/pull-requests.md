# Declare a pull request

This page is for authors and maintainers of a repository with `[history]` that lands pull requests as a merge or squash commit. At the end you have a description that declares the change, and a check that tells you before the merge whether it is complete.

The description of a pull request becomes the message of the commit that lands it. That commit owns the lines the change lands, so its message declares their generation and human review ([How a line gets its levels](history.md)). A wrong or missing declaration can't be fixed by editing history later, so `aisignoff check-pr` checks the description, the proposed files and their review records while the pull request is still open.

Without `[history]` (static mode), the annotations of `SIGNOFF.toml` declare the files, and the description is checked against the built-in rules only ([Kinds of pull requests](#kinds-of-pull-requests)).

## What a description declares

- **Generation:** the highest level of any substantial part of the change (G0–G3), with every model that wrote a part for G1–G3.
- **Human review:** the level the responsible person reached (H0–H3). With template boxes, the person is the pull request's author, or for a bot the person it names.
- **No AI review.** An independent AI review goes into a record file of the review folder, which the reviewer adds to the branch ([Record a review](record-a-review.md)). An `AI-Review` level other than `A0`, a ticked A1–A3 box or a filled-in `AI-Reviewed-by`, `AI-Review-Report` or `AI-Review-Findings` line fails the check.

A description gives each axis in one of two forms: the boxes of a pull request template, or key lines.

```text
AI-Generation: G3
Assisted-by: Claude Opus 6 (Anthropic) [effort=high]
Human-Review: H1
Reviewed-by: Jane Doe <jane@example.com>
```

Don't mix them for one axis: a level line next to a ticked box of the same axis fails, even when the two agree. The [contract](contract.md#43-commit-messages-and-pull-request-descriptions) has the full grammar; [Levels and findings](levels.md) says what each level means.

## Steps

1. **Get the description to fill in.** `gh pr create --body-file` and the API start from an empty description, so GitHub's template would be lost. `aisignoff pr-body > description.md` prints the repository's template, or its owner's default, or a short form with key lines ([`pr-body`](commands.md#pr-body)). An AI agent adds `--model` and `--effort` to tick its own box ([Work with AI agents](agents.md)).
2. **Declare the generation.** Tick exactly one G box and the box of every model that wrote a part.
3. **Sign off.** The responsible person ticks the highest H level they reached. Nobody else ticks it for them.
4. **Take in the target.** Fetch it, and merge or rebase it into the topic, so that the topic contains its current tip.
5. **Get an AI review, if the gate asks for one.** The reviewer records it on the branch after the sync ([Record a review](record-a-review.md)). A sync that changes a reviewed file's bytes needs a new review of that file.
6. **Check it.** Run the check below in a clean checkout of the topic, then open the pull request. CI runs it again on every change of the target, the topic or the description ([Set up CI](ci.md#pull-requests)).

## The check before the merge

```bash
git fetch origin
git merge origin/main
aisignoff check-pr --base origin/main --landing-branch main --topic HEAD \
  --declare-from description.md --author "$AUTHOR"
```

| Option | What to give |
|---|---|
| `--base REV` | the current tip of the target branch, as fetched |
| `--landing-branch NAME` | the name of that branch |
| `--topic REV` | the tip of the pull request's branch. In CI, take it from the host, not from the checkout |
| `--declare-from FILE` | the description (`-` for standard input) |
| `--author LOGIN` | the pull request's author, as the host names them. Before you open one, give your own login |

The checkout must be the topic, or a merge preview of the target and the topic that you name with `--preview-topic` as well. Tracked files must be committed: the check reads the committed tree, not the working tree.

The command prints a JSON object with two results. **Candidate** judges the proposal under its own configuration and gate; its status is the exit code. **Protection** says whether the proposal changes [protected inputs](protection.md) such as `SIGNOFF.toml` or the gate file. Each is `0` (passes), `1` (refused) or `2` (couldn't be checked). To read the text of Candidate's result:

```bash
aisignoff check-pr --base origin/main --landing-branch main --topic HEAD \
  --declare-from description.md --author "$AUTHOR" | jq -r .candidate.output
```

The [command reference](commands.md#check-pr) lists every option and [which keys are stable](commands.md#stable-keys); the [contract](contract.md#68-the-check-of-a-pull-request) has the table of both statuses for every kind of failure.

To see a branch's levels without a description, use `aisignoff lint` or `aisignoff report`. To see the levels the change would land with, `aisignoff diff origin/main --declare-from description.md` ([Reports](report.md#the-lines-of-a-change-aisignoff-diff)).

### What Candidate checks

- **The description is complete.** Generation and human review, each with the names it needs: the models for G1–G3, and a responsible person. It declares no AI review. A `Reviewed-by` that names a bot fails.
- **It meets the rules.** The [built-in rules](levels.md) and those of the proposal's [gate](gate.md): which models may write each path, which reviews each path needs, the minimum levels. Each line the change lands is judged by the rules of its own path.
- **No branch commit claims more.** A commit of the branch whose message says a higher `AI-Generation` than the description fails. The description declares the highest generation of everything that lands.
- **The topic contains the current target.** If the target has moved on, take it in and check again. A merge preview must have the target and the topic as its parents, in this order, and the topic's tree.
- **The change's own AI reviews are `self` records of what lands.** Each entry names one file and its blob, and the committed file must still have that content. An entry for a file the change doesn't touch fails, and so does any record of another kind: a review of landed lines goes into a pull request of its own. A landing file without a `self` entry contributes A0. Several reviews of the same files may be recorded; they [combine](reviews.md).
- **Records are add-only.** A pull request can't modify, rename or delete a file of the review folder, and can't remove a `[[commits]]` or `[[attestations]]` entry of `SIGNOFF.toml` that still covers lines. It may delete a record file that covers no line. [Fix mistakes](fixing.md) has what to do instead, also for a revert.
- **Changed annotations and corrections are judged by what they declare.** Every file that `SIGNOFF.toml` declares differently after the change is checked with the gate's rules for its path. A new `[[commits]]` entry is checked on the axes it sets.
- **A changed policy is usable.** A change may adopt history, move the review folder or change the gate together with other changes. The proposed gate, and any organisation default it inherits, must be usable. [Contract 4.4](contract.md#44-the-review-folder) has the rules for moving the folder.

A change of a protected input gives Protection `1` and leaves Candidate as it is. Whether such a change may land is for the host to decide ([Protect policy and check inputs](protection.md)).

The check is a spot check against honest mistakes. It doesn't prove that a review took place, or that the description stays the same until the merge.

!!! warning "Read the merge box before you merge"
    The commit that lands carries the text in GitHub's merge box, not the description at the click, and the box can hold an older text. After you edit the description, such as ticking the H box, reload the pull request page and read the message in the box. If an older text lands, `lint` fails on the default branch, and a person corrects the commit with `aisignoff correct` ([The merge box held an older description](fixing.md#the-merge-box-held-an-older-description) has the safe ways to merge and the repair).

## Kinds of pull requests

- **A change** lands lines. Its description declares them, and its own AI reviews are `self` records on its branch.
- **A review** only adds files to the review folder: records of reviews of what has landed, their reports and evidence. It needs no declaration, and a `self` entry in it fails, since its landing commit lands no line. A pull request that only deletes record files that cover no line needs no declaration either. Its description must still not declare an AI review, and any generation it gives is compared with the branch's commits.
- **A change of `SIGNOFF.toml` alone** has no lines to declare, since AIsignoff never declares `SIGNOFF.toml` itself. Its description still declares the change and must be complete: that is the person's signoff of it. Protection reports the change.
- **A pull request opened by a bot** (an author whose login ends in `[bot]`) names the human who answers for it on a line `Responsible person: @jane`, and ticked H boxes are then by that person ([Pull request descriptions](history.md#pull-request-descriptions) has the rules). A review that a bot opens needs the line too, although it declares nothing else. `aisignoff pr-body --responsible jane` adds it ([Bots that open pull requests](agents.md#bots-that-open-pull-requests)).
- **In static mode** (no `[history]`) there is no gate and no `self` record: the description is checked against the built-in rules, and the topic must contain the current target. Protection applies only if one of the two sides uses history mode.
- **Without `SIGNOFF.toml`** on either side, the check validates the description alone. A proposal that removes the file passes Candidate on its description and the rules of the transition; `lint` fails after it lands, since no file is declared.

## Stacked pull requests

A pull request into another topic branch lands nothing on the default branch, so check only those into the default branch (with `branches: [main]` under `pull_request`). When the lower pull request lands:

1. Retarget the next one to the default branch.
2. Take the default branch into its tip, and run the check again.
3. Record new reviews only of files whose reviewed content or path changed.

Plan for one sync push per remaining pull request when its turn comes. After a squash merge, rebase the remaining work onto the default branch: merging the target without rebasing can leave the lower commits in the range whose generation is compared with the description.

## Merge queues

A merge queue checks the commit that will land, with its final message, by `aisignoff lint` ([Set up CI](ci.md#merge-queues) has the setup). `check-pr` refuses a queue's run: keep the check of the pull request required, and add the queue's `lint` next to it. The queue's check needs no description. A message left empty fails it only with `undeclared = "error"` or `require-trailers-since` ([`[history]`](signoff-toml.md#history)); otherwise its lines take the annotations, as any commit that declares nothing.
