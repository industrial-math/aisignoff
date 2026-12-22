# Record a review

This page is for a reviewer, a person or an AI, and for whoever arranges the reviews of a repository in history mode. At the end, the review is recorded where AIsignoff reads it, and the check before the merge accepts the record. [Reviews](reviews.md) explains what a record covers and how reviews combine; [Levels and findings](levels.md#ai-review-a0-to-a3) defines the levels.

## Which record

| What was reviewed | Who | Record | Lands with |
|---|---|---|---|
| A pull request, before the merge | an AI reviewer | `aisignoff attest --self -a …`: a record file in the review folder | the pull request itself |
| Code that has landed | an AI reviewer | `aisignoff attest --commit REV -a …` or `aisignoff attest PATH -a …`: a record file in the review folder | a review pull request of its own |
| Code that has landed | a person | `aisignoff attest PATH -H …` or `aisignoff attest --commit REV -H …`: an entry of `SIGNOFF.toml` | a pull request that a maintainer lands |

A person's review of a pull request before the merge is no record: it is the human review in the pull request's description ([Declare a pull request](pull-requests.md)).

## Review a pull request before the merge

These steps are for an AI reviewer. The person who runs it, or the agent that starts it, makes sure it is independent: a new session, without the conversation that wrote the change.

1. **Get the brief.** Run the guide of the release that the repository's CI pins, on the pull request's branch:

    ```bash
    aisignoff guide --role review
    ```

    It prints the repository's settings and the gate's rules for reviewers: which models may review at which level, and how to name them.

2. **Choose the level** that the review will meet ([AI review](levels.md#ai-review-a0-to-a3)):
    - **A1:** a new session reviews everything it records. Any model, also one that wrote the change.
    - **A2:** as A1, by a model that isn't in the description's `Assisted-by` and that the gate's rules accept for the path. It writes a report.
    - **A3:** as A2, and the reviewer produces new evidence (tests, benchmarks, scripts, derivations) and commits it with the report.

3. **Review, and change nothing.** Read the whole diff of each file you will record. Report what you find; don't fix it. The fixes are the author's ([The record of a review](levels.md#the-record-of-a-review)).

4. **Write the report** into the review folder, such as `reviews/pull14.md`, starting from [`examples/review-report.md`](https://github.com/industrial-math/aisignoff/blob/main/examples/review-report.md). Give each finding its [severity](levels.md#severity), and keep problems that were there before the change apart. For A3, put the evidence next to it, such as `reviews/pull14/`.

5. **Record the review** on the branch:

    ```bash
    aisignoff attest --self -a A2 --findings minor --to reviews/pull14.toml \
        --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high]" --report reviews/pull14.md
    ```

    - `--self` writes one entry per file that the change changes, with the file's content at `HEAD`. The checkout must be clean: commit the change first.
    - `--findings` is the most severe finding. To give one file its own, add `--finding major=src/solver.py`; `--findings` is then that of the other files.
    - To record only the files you read, name them: `aisignoff attest --self -a A2 … src/solver.py tests/test_solver.py`. The other files of the change have no AI review (A0).
    - Name the model as the gate's ranking names it, with its effort. Add a note after a comma (`…, new session`), never the report: it goes into `--report`.
    - An A1 review needs no `--report`.

6. **Commit the record and the report** to the pull request's branch, with the evidence of an A3 review:

    ```bash
    git add reviews/pull14.toml reviews/pull14.md
    git commit -m "Record the A2 review of the solver change"
    ```

    The record belongs to the change: its description declares only generation and human review, never the AI review.

7. **Check it**, as the pull request's CI does ([Declare a pull request](pull-requests.md)). Its output shows the AI review of the change as a whole, such as `Pull request AI review: A2 (findings: minor)`.

### After a change of a reviewed file

The check compares each entry with the file as the change has it. If a reviewed file changes after the review (a fix, a rebase, a merge from the target), the check fails and names the file. Review it again, then record the new state:

```bash
aisignoff attest --self -a A2 --findings none --to reviews/pull14-2.toml \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high]" --report reviews/pull14-2.md
```

This writes a new record and removes the entries of the branch's records that name a state that is gone, or a file the change no longer changes. It says what it removed. Write a new report, keep the old one, and commit the new record together with the deletions (`git add -A reviews/`). Sync the branch with the target before the final review, so that the sync doesn't change a reviewed file afterwards. [A further round](reviews.md#a-further-round) has the rules.

## Review code that has landed

A later AI review goes into a pull request of its own, a *review*, which only adds files to the review folder.

1. Start a branch from the current default branch.
2. Review, and write the report into the review folder.
3. Record what you reviewed:
    - the diff of a landed pull request, by its merge or squash commit:

        ```bash
        aisignoff attest --commit 6686c01 -a A2 --findings none --to reviews/2026-12-pr14.toml \
            --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high]" --report reviews/2026-12-pr14.md
        ```

        Without paths, it writes one entry for the whole commit; with `--finding SEVERITY=PATH`, one entry per file. Name the files after the commit to record only those.

    - a whole file, as it is now: `aisignoff attest src/solver.py -a A2 …`. With `--at REV`, the file as it was at that commit; its content must have been on the default branch.
4. Commit the record and the report, and open the pull request. Its description declares nothing; a bot that opens it still names its responsible person (`Responsible person: @login`).

To clear a finding, review both the commit with the finding and the commit that fixed it, at least as deep as the review that found it, and record both in one record file ([How reviews combine](reviews.md#how-reviews-combine)).

## Record a person's review

A person who reviews landed code records it in `SIGNOFF.toml`:

```bash
aisignoff attest src/solver.py -H H2 --reviewed-by "Jane Doe"     # the whole file, as it is now
aisignoff attest --commit 6686c01 -H H2 --reviewed-by "Jane Doe"  # the lines a commit landed
```

Land the entry in a pull request. It changes `SIGNOFF.toml`, so [Protection](protection.md) reports it, and the host decides who may land it. Only a person records a person's review: an agent leaves this to them.

## What the check accepts

For every record entry a pull request adds, the check before the merge requires:

- **findings,** of any severity: a finding is recorded, never a threshold;
- **for A2 and A3, the report:** a link, or a regular file that the pull request adds or changes;
- **a reviewer** that names a model, isn't a self-check, and for A2 and A3 isn't a model of `Assisted-by`;
- **the gate's rules** for the reviewer, for each path the entry covers ([The gate](gate.md));
- **for a `self` entry,** the file and content it names, as the change has them ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch));
- **for a review,** a target on the default branch, and no `self` entry.

Records are add-only. A record that turns out wrong after it landed is corrected by [starting fresh](fixing.md#a-landed-ai-review-is-wrong), not by editing it.
