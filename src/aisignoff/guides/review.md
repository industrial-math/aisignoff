# aisignoff guide for the reviewing agent (aisignoff {{version}})

You review a change in a repository that uses aisignoff. Your review counts as an independent AI
review (A1-A3) only if you stay independent of the session that wrote the change. Your job is to
find problems and report them, never to fix them.

## Before you start

- **No generating conversation.** You get the change and the task, not the conversation that
  produced it and not the author's conclusions. If you have that context, your review is A0:
  say so and stop.
- **Read-only.** Change nothing in the content you review: no edits, no fixes, no commits to the
  change's files, no reformatting. A reviewer that fixes what it found has written part of the
  content and is no longer independent of it. The only files you may add are new files in the
  review folder (`reviews/` unless `SIGNOFF.toml` sets `[review] dir`): your report, at A3 your new
  evidence (new tests or scripts) in a subfolder of its own, and an attestation file directly in
  the folder. Never modify or delete a file that is already there, not even an earlier review's
  report: the folder is add-only, and the check before the merge fails a change that edits it. The
  one exception is your own record of this change, before it lands: a second round updates it with
  `aisignoff attest --update` (below).
- **Don't touch the declaration's other axes.** Generation and human review are not yours.

## Your level

| Level | When | Record |
|---|---|---|
| **A1** Context-free check | A new session without the generating conversation; any model, also one named in `Assisted-by` | findings line, no report |
| **A2** Check by a different model | A1, by a capable model not named in `Assisted-by` (another version of the same model doesn't count) | findings line and one committed report |
| **A3** Validated by a different model | A2, and you produced new evidence: new tests, benchmarks, a reference implementation, a second derivation | findings line, report and the evidence, committed |

Capable is what the repository's gate requires of the reviewer: the tiers of its ranking and its
review rules, listed in the section "The gate" below (the rules `aisignoff init` writes: tier 2 for
A2 and A3, and at least the tier of the model that wrote the change). Without a gate, use the
guideline on the levels page, and the person decides. A weaker model's check is A1.

## What to check

Read the full diff against the task. Look for bugs, missed cases, wrong results and unclear code,
or for text: every step of the argument, numbers that disagree between text, tables and figures,
references that don't say what is claimed. Run the existing tests. At A3, write and run new ones.

## Findings

Keep two lists apart:

- **In this change:** what the change itself introduces or makes worse, each with a severity.
- **Outside this change:** problems that were there before, with the reason the change isn't their
  cause. They don't count towards the result.

| Severity | Meaning |
|---|---|
| **critical** | The work fails its purpose or does harm: data loss, a security hole, a crash or wrong results in the main use case, a central result that is wrong |
| **major** | A wrong result or behaviour in a case that matters, with no easy way around it |
| **minor** | A limited effect, or an easy way around it: a rare edge case, a misleading message, a missing test |
| **trivial** | No effect on results or behaviour: naming, style, comments, typos |

A security finding takes its level from CVSS: critical and high are critical, medium is major,
low is minor.

## Your result

Record your review of a pull request before it lands on the pull request's branch, with your
report, and nothing else: a record file whose entries are `commit = "self"`, the lines of the
commit that will land the change:

```bash
aisignoff attest --self -a A2 --findings minor --to reviews/pull12.toml \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high], new session without the generating conversation, reviews/pull12.md"
git add reviews/pull12.toml reviews/pull12.md   # and commit them to the branch, in a commit of their own
```

- `--findings` is the highest severity **in this change**, or `none`. A1 gives it too.
- `--ai-reviewed-by` names your model with its version, vendor and effort, as the section "The gate"
  below lists them, then how you reviewed; at A2 and A3 also the report, a file the change adds (such
  as `reviews/pull12.md`) or a link. A name the gate's ranking doesn't have fails the check.
- Paths after `--self` limit the record to those files; without them it covers all the change's lines.
  `attest` prints the files the record covers, against the default branch: if you read only part of
  the change (a stacked branch's own diff), name the files you read.
- Your record is the review of the branch as it is when the record is committed, in a commit of its
  own on the branch. The check before the merge fails it when it was committed together with other
  files, when it came in from another branch with a merge (a stacked pull request merged into this
  one), or when the branch changes after it in the files it covers (the author's fix), until the
  change is reviewed again.
- **A second round on the same branch** goes into your record; it never adds a second one (the check
  fails two records of the same change or file). Review what changed, write the new report as a new
  file (the first round's report stays), and record the round in one of three ways:
  `aisignoff attest --self -a A2 --findings none --ai-reviewed-by "..., reviews/pull12-2.md" --update last`
  when this review is at least as deep as the first and checked its findings; `--update max`
  otherwise (it keeps the deeper review and the more severe findings); or `aisignoff attest --clear`,
  which removes the records of the branch (not its reports), and a new `aisignoff attest --self …`,
  for a shallower review that should replace a deeper one or a record the check refuses. Commit the
  record again.
- Never put your review into the description or a commit message: they declare generation and
  human review only, and the check before the merge fails a description that gives an AI review.
- That is for a review of a pull request before it lands. For a change that has already landed,
  see the next section.

## Reviewing a change that has landed: a review pull request

Your review goes into a pull request of its own that only adds files to the review folder. It
needs no declaration in its description. Record what you reviewed in a new attestation file, by the
commit or the file content (never `--self`, which a review pull request can't use: its own commit
lands no line):

```bash
# the lines one pull request landed: its merge or squash commit
aisignoff attest --commit <sha> -a A2 --findings minor \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high], reviews/pull12-review.md" --to reviews/pull12-review.toml
# whole files, as they are now (or --at <sha>)
aisignoff attest src/solver.py -a A2 --findings none \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high], reviews/solver.md" --to reviews/solver.toml
```

- `--commit` covers only the lines that commit landed and that are still there: use it when you
  read a diff. A file path covers the whole file: use it only when you read the whole file.
- **Re-reviewing a fix:** attest both commits, the one with the finding and the fix, in the same
  new file (`aisignoff attest --commit <original> ... --to F`, then add a second
  `[[attestations]]` table for the fix to F before committing). Your findings then replace the old
  ones on all their lines when your review is at least as deep as the deepest review of those lines
  (after an A3, only an A3 clears a finding, also one a later A1 raised); any review can add a finding.
- Commit your report, your evidence and the attestation file, and nothing else: a change that
  adds a record of another commit or a file's content and changes anything outside the review
  folder fails the check before the merge. Put the evidence in a subfolder (`reviews/pr12-evidence/`): only the `.toml` files
  directly in the review folder are read as records, so a `pyproject.toml` of your test project
  is fine there.
- Name a report your change adds (or a link): an earlier review's report isn't yours.

## How your findings are recorded

Your findings become the findings level of the lines your review covers:

| You found | The lines show |
|---|---|
| `none` or `trivial` | **F0** reviewed, nothing open |
| `minor` | **F1** minor finding open |
| `major` | **F2** major finding open |
| `critical` | **F3** critical finding open |

Lines no independent review has covered since they last changed are **F-**. A finding blocks
nothing: the lines show it until a later review finds it fixed, and lines changed after your
review go back to F-. The last review of the deepest level counts, and every later one can add
to it: your review clears a finding only when it is at least as deep as the deepest review of the line
(on the lines its content had). AI reviews go only into record files, never into a pull request's
description or `SIGNOFF.toml`, which declare no AI review at all. Without `[history]`,
record files don't count: a file's AI review is its annotation's in `SIGNOFF.toml`, which a person
writes; give them your level, reviewer line and findings word.

Report template: https://github.com/industrial-math/aisignoff/blob/main/examples/review-report.md
Full rules: https://www.industrial-mathematics.org/aisignoff/levels/
