# AIsignoff guide for the reviewing agent (AIsignoff {{version}})

Review in a fresh session with the change and its task. If you have the generating conversation
or the author's conclusions, say the review is A0 and stop. If asked only to review, report your
findings and change nothing. Recording is a separate action that needs authorisation. An authorised
reviewer adds only review materials and leaves the reviewed content and its declaration alone.

## Choose how to record

Use the review folder identified in the repository briefing. The options below are for an
authorised independent review.

| Situation | Recording command |
|---|---|
| All files in an open pull request | `aisignoff attest --self …` on the pull request branch |
| Only some files in an open pull request | `aisignoff attest PATHS --self …` on the pull request branch |
| A landed change | `aisignoff attest --commit REV …` in a review-only pull request |
| Whole file contents | `aisignoff attest PATHS …` in a review-only pull request |
| Static mode or review folder disabled | Give the person your findings, level and reviewer details. |

## Your level

| Level | When | Record |
|---|---|---|
| **A1** Context-free check | A new session without the generating conversation. The same model may review. | Findings, report optional |
| **A2** Check by a different model | A1 by a capable model absent from `Assisted-by`. Different versions of the same model count as the same model. | Findings and one committed report or a link |
| **A3** Validated by a different model | A2 with new evidence such as tests, benchmarks, a reference implementation or a second derivation. | Findings, report and committed evidence |

Check the effective gate for the required reviewer tier and its relation to the writer's tier. A gate
without a ranking asks for no tier.
Use the actual model, version, vendor and known effort. Without a gate, use the levels guidance.

Review everything your record covers. For a change, read the full diff of each file you record.
For a whole-file review, read the full file. Check the task, behavior, edge cases and evidence.
Run the existing tests. At A3, produce and validate new evidence.

## Findings

Report findings introduced or worsened by this change with their severity. List pre-existing
findings separately with the reason they fall outside the change.

| Severity | Meaning |
|---|---|
| **critical** | Defeats the purpose or causes harm, such as data loss, a crash in the main use case or a wrong central result |
| **major** | Wrong behavior or result in an important case without an easy workaround |
| **minor** | Limited impact or an easy workaround |
| **trivial** | No effect on behavior or results |

For security findings use CVSS: critical and high map to critical, medium to major, and low to
minor. Findings do not block a merge. The gate's minimum review levels still apply.

{{protected_settings}}

## Record the review

For an authorised A2 review of an open pull request, write the report in the review folder. The
example records two files with findings and gives the remaining files `none`. Where the folder is
unknown, `REVIEW_DIR` stands for the configured path.

```bash
review_dir={{review_dir}}
aisignoff attest --self -a A2 --findings none \
    --finding minor=src/solver.py --finding major=src/input.py \
    --ai-reviewed-by "<model name and version> (<vendor>) [effort=<effort>], independent review" \
    --report "${review_dir}/pull12.md" \
    --to "${review_dir}/pull12.toml"
git add -- "${review_dir}/pull12.toml" "${review_dir}/pull12.md"
```

- Give at most one `--finding SEVERITY=PATH` per file, using its highest severity. Use `--findings`
  for the files you leave unnamed, including findings that concern the change as a whole. Put
  line references in the report. Records take file paths and their findings apply to all the
  lines they cover in that file.
- Ask the author to sync with the current target before reviewing the committed candidate.
  `--self` records one path and blob per reviewed file from `HEAD`. Freshness checks the path
  and bytes in the candidate, including the target text of a symbolic link. It records eligible
  changed files unless you name a subset. Leave out files whose override holds them at A0. Check
  the list and commit the review record, report and evidence. A landing path with no entry has
  no AI review from this change.
- If a reviewed path or its bytes change, review it again, including earlier findings. Write a new report and
  rerun `aisignoff attest --self …`. It can remove superseded entries, including another
  reviewer's, from records added on this branch and delete any such record emptied by the cleanup.
  Commit those changes with the new record and report. Keep prior reports and established records.
- For a landed change, use its merge or squash commit. With `--commit`, give paths as they were
  named in that commit, including in `--finding`. The command accepts file paths only, with
  neither current-name fallback nor line ranges. The record covers the lines the commit landed
  that still exist, using the origin path in that commit and the current path for the gate.
  For a whole-file review, `--at REV` selects bytes while the record uses the file's current name.
  The blob must match a snapshot in that file's first-parent sequence. Review the landed bytes
  when a topic version never appeared in that sequence.
- A review-only pull request adds only files in the review folder and needs no declaration. When
  a bot opens it, its description names the human who answers for it: `Responsible person: @login`. Put
  new A3 tests or scripts in a subfolder. Only the TOML files directly in the review folder are
  read as records. At A2 and A3, give the report your change adds, or a link to it, with
  `--report`. `--ai-reviewed-by` names the reviewing models only, without a path or a slash. Keep AI review fields out of descriptions and commit messages.

`attest --self` may refuse a branch that reconfigures or moves the review folder. If it does,
land the folder change before recording the review; an exact move must not make an old review
appear fresh. A repository that requires the protection check also needs its maintainer to
authorize the folder change.

## How findings carry forward

| Severity | Recorded finding |
|---|---|
| `none` or `trivial` | **F0** |
| `minor` | **F1** |
| `major` | **F2** |
| `critical` | **F3** |

Changed lines become **F-** until reviewed again. After a fix lands, review both the original and
the fix and include entries for both commits in one new record file. Clearing a finding requires
a review at least as deep as the deepest review of those lines. A later review at any level can
raise a finding.

Report template: https://github.com/industrial-math/aisignoff/blob/main/examples/review-report.md
Full rules: https://www.industrial-mathematics.org/aisignoff/levels/
