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
  one exception is your own record of this change, before it lands: `aisignoff attest --self`
  replaces its entries of a file that changed since (below).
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

Read the full diff of every file your record names, against the task: a level is of what the record
covers, all of it. Look for bugs, missed cases, wrong results and unclear code,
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
report, and nothing else: a record file whose entries are `commit = "self"`, one per file you
reviewed, each with the file's content at `HEAD` (its blob), for the lines the commit that will land
the change lands in that file:

```bash
aisignoff attest --self -a A2 --findings none --finding minor=src/solver.py --to reviews/pull12.toml \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high], new session without the generating conversation, reviews/pull12.md"
git add reviews/   # your record and your report, and nothing else; commit them to the branch
```

- Record each finding on the file it is in: `--finding major=tests/test_x.py`, repeatable, one per
  file. `--findings` is the severity of every file you didn't name, usually `none`. A finding that
  concerns the change as a whole, or that you can't put on one file, goes into `--findings`, which
  then marks every file you didn't name. A1 gives them too.
- The finest unit of a record is a file of a commit: name lines in your report, not in the record.
  A finding in a file marks the lines the change lands in that file, all of them.
- `--ai-reviewed-by` names your model with its version, vendor and effort, as the section "The gate"
  below lists them, then how you reviewed; at A2 and A3 also the report, a file the change adds (such
  as `reviews/pull12.md`) or a link. A name the gate's ranking doesn't have fails the check.
- Without paths, `--self` records every file the change changes (against the default branch);
  paths after it limit the record to those files. Name the files you read, if you read only part of
  the change (a stacked branch's own diff): each file you name is reviewed at your level, its whole
  diff in the change, and a file without an entry has no AI review. `attest`
  prints the files it recorded. It leaves out files under `precedence = "override"`, which the
  override declares A0 whatever you review, and names them.
- `attest --self` records what is committed: commit nothing yourself but your record and your
  report. It refuses a file you would record that has uncommitted changes.
- **Your record names the content you reviewed.** The check before the merge compares each entry
  with the file as the pull request has it, and fails an entry whose file changed since (the
  author's fix, also one folded into an earlier commit, a rebase or a merge that changes it). It
  doesn't matter where your record is committed or what comes after it; another reviewer may record
  a review of the same change too. If the default branch renamed or deleted a file you reviewed, the
  check fails your entry too: once the author has taken the default branch in, review the file
  under its name there and record it again.
- **After any change of a file you reviewed, review again.** Review it as it is now, the earlier
  findings included, write the new report as a new file (the first round's report stays), and run
  `aisignoff attest --self …` again: it records the files as they are now, and removes from the
  branch's record files the entries of their earlier content and of files the change no longer has
  (a renamed file's old name; a file left without entries is deleted). It replaces them whatever
  their depth, also a deeper review's with findings: "a shallower review can't clear a finding"
  orders the records that have landed, not the rounds on a branch.
  Commit what it changed with the new report.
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
aisignoff attest --commit <sha> -a A2 --findings none --finding minor=src/solver.py \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high], reviews/pull12-review.md" --to reviews/pull12-review.toml
# whole files, as they are now (or --at <sha>)
aisignoff attest src/solver.py -a A2 --findings none \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high], reviews/solver.md" --to reviews/solver.toml
```

- `--commit` covers only the lines that commit landed and that are still there: use it when you
  read a diff. With `--finding` it writes one entry per file the commit changed, each with its own
  findings. A file path covers the whole file: use it only when you read the whole file.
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

Your findings become the findings level of the lines your review covers, each file with its own
findings if you gave them per file:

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
