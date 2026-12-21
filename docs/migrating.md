# Upgrading to 1.0

This page is for the maintainers of a repository that pins a 0.x release of aisignoff. Once you have done the steps, the repository's configuration, records and workflows are in the 1.0 form, CI and the pre-commit hook run 1.0.0, and you know which levels changed.

1.0.0 does what 0.67.0 does. **From 0.66.2 or 0.67.0,** raise the pin ([step 8](#8-raise-the-pin-everywhere-at-once)). **From an earlier release,** go through the steps in order. Each step says which releases it concerns; skip it if yours is newer. The [older steps](migrating-0x.md) have the details of each release, and the [changelog of 0.x](changelog-0x.md) lists every **Levels** change between your release and 0.67.0.

## 1. Save the results of the old release

Every line is worked out from the whole history on each run, so a release that reads a line differently changes its levels after the upgrade. Save what the old release says first. Check out a commit of the default branch, with a clean work tree, and run with the old pin:

```bash
aisignoff report --json --landed > /tmp/aisignoff-before.json
aisignoff gc --dry-run
```

Keep the files outside the repository. You compare them in [step 9](#9-compare-the-results).

## 2. Convert an old `SIGNOFF.toml`

1.0 reads `version = 4` only, the format of `SIGNOFF.toml` since 1.0.0rc6. A `SIGNOFF.toml` with `version` 1 to 3, an `AIDECL.toml` or a `SIGNOFF.snapshot.json` (which `aisignoff freeze` wrote up to 0.16) is from an early release. Convert it with the [documentation of v0.29.2](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md) and the release it names, then come back here. A leftover `SIGNOFF.snapshot.json` is an ordinary file for 1.0, which needs a declaration: delete it.

## 3. Make `SIGNOFF.toml` valid

1.0 refuses a key it doesn't know (exit code `2`), so a key that a release removed stops every command. Run `aisignoff lint` with 1.0.0 on a branch: each message names the key or entry. Correct these, and commit the result to the default branch:

| What | Concerns releases before | What to do |
|---|---|---|
| `[policy]`, `[history] merge-method` | 0.29 | move the minimum levels of `[policy]` into the [gate](gate.md)'s `[[review]]` rules, delete both ([To 0.29](migrating-0x.md#to-029)) |
| `[review] recheck` | 0.30 | delete it |
| AI review keys in `SIGNOFF.toml` with `[history]` | 0.31 | delete every `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings`: with `[history]`, AI reviews come only from the review folder ([To 0.31](migrating-0x.md#to-031)) |
| `"TODO"` as a level | 0.33 | write the level, or delete the annotation ([To 0.33](migrating-0x.md#to-033)) |
| an abbreviated commit hash | 0.36 | write the full hash: `git rev-parse 6686c01` prints it ([To 0.36](migrating-0x.md#to-036) has a command for each kind of file) |
| `[history] review-dir-at` | 0.55 | see [To 0.55](migrating-0x.md#to-055) before you upgrade: it is removed together with an `ai-reviews-since`, which resets AI reviews |
| a `[review] dir` such as `"./"` | 0.57 | write the folder's name, or `""` for no folder ([To 0.57](migrating-0x.md#to-057)) |
| a 40-digit hash in a SHA-256 repository | 0.58 | write the full 64-digit hash, which the message prints |
| a lone carriage return as a line end | 0.64 | use `\n` or `\r\n` |

The [`SIGNOFF.toml` reference](signoff-toml.md) has every key of 1.0.

## 4. Record the AI reviews of old commit messages

Concerns repositories with `[history]` that landed AI reviews in commit messages before 0.37. Since 0.37, history reads no AI review from a message: such lines are A0 until a record file covers them, and `lint` notes how many commits name one. To keep a review, record it in the review folder with [`aisignoff attest --commit`](commands.md#attest), or with the [migration script of v0.51.0](https://github.com/industrial-math/aisignoff/blob/v0.51.0/examples/migrate-ai-reviews.py). [To 0.37](migrating-0x.md#to-037) says how the order of reviews and the findings change, and which commits not to migrate.

## 5. Make the gate file valid

Concerns repositories with `.github/aisignoff-gate.toml`, and organisations with a default `aisignoff/gate.toml` in their `.github` repository. An organisation corrects its default before its repositories raise their pin. The [gate](gate.md) describes the file. 1.0 refuses:

- a `tier` or `min-tier` that isn't an integer of `0` or more (0.66, 0.66.2). Write `0` for a negative `min-tier`; it asks for the same;
- a rule that asks for a tier (`min-tier` or `tier-diff` above `0`) while neither file has a `[[model]]` (0.58). Add the ranking, or set both to `0`;
- an effort given twice in one `tier` table, in any case (0.58);
- a model whose name or vendor has a slash (0.59): no review can name it.

Where a ranking has the same model and version from two vendors, declarations and reviews name the vendor too: `Nova 2 (Hi)` (0.60).

A repository's own gate file that can't be used fails Candidate (`1`) for every pull request; a pull request can repair it. An inherited default that can't be used stops the check of every repository that inherits it (`2`).

## 6. Check record files and descriptions

Landed record files are read as they were, and so are landed commit messages. What changes is what a new pull request may add:

- **A change records its own review with `attest --self`.** Each `self` entry names a file and the content that was reviewed ([To 0.41](migrating-0x.md#to-041)).
- **The report goes into `AI-Review-Report`**, not into `AI-Reviewed-by`: `--ai-reviewed-by "GPT Sol 6.2 (OpenAI)" --report reviews/pull14.md` (0.59). Every new A1 to A3 entry gives its findings and names a reviewing model. Update scripts and agent prompts that call `attest`.
- **A description declares no AI review**, in any form: no `AI-Review` line above `A0`, no filled-in `AI-Reviewed-by`, `AI-Review-Report` or `AI-Review-Findings`, no ticked A1 to A3 box (0.37, 0.63, 0.64).
- **A record file that 1.0 can't read** stops `lint` and the reports. Delete it in a pull request ([To 0.59](migrating-0x.md#to-059)).

## 7. Replace the check of pull requests

Concerns workflows that ran `lint --declare-from` (before 0.61). 1.0 checks a pull request with [`check-pr`](commands.md#check-pr), which gives two results: Candidate and Protection. `lint` with one of the old options stops with exit code `2`. [To 0.61](migrating-0x.md#to-061) has the table of old and new options. In short:

```bash
aisignoff check-pr --base "$BASE_SHA" --landing-branch main --topic "$TOPIC_SHA" \
  --declare-from description.md --author "$PR_AUTHOR"
```

- `--base` is the tip of the target branch as fetched from `origin`, not a local branch (0.62).
- `--topic` is the tip of the pull request's branch: `github.event.pull_request.head.sha` on GitHub, never `$GITHUB_SHA` of a `pull_request` run (0.57, 0.60). Where the job checks out the merge preview, pass the same commit as `--preview-topic`.
- `--author` is required on every host (0.62).
- `--landing-branch` takes the branch's name without its remote: `main`, not `origin/main` (0.64).

Copy the step from the [CI guide](ci.md), or the example workflow [`signoff-proposal.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-proposal.yml), which shows the two results as two checks. On the host, require Candidate, and Protection where only maintainers may change the protected settings ([Protection](protection.md)). Nothing in aisignoff allows a protected change any more: drop `--allow-protected-change`. Change the required checks once the new ones have run, and keep the old pin until then, since an old workflow fails with 1.0.

On a host other than GitHub, set `GIT_HOST` in the trusted runner's configuration ([contract 8](contract.md#8-environment)).

## 8. Raise the pin everywhere at once

Run the same release in every workflow and in the pre-commit hook ([contract 9](contract.md#9-what-a-repository-must-do)):

- `AISIGNOFF_VERSION` in the workflows, or the version input of the organisation's reusable workflows;
- `rev:` of the pre-commit hook;
- the Actions variable that tells [`aisignoff guide`](commands.md#guide) which release CI runs ([The version pin](ci.md#the-version-pin)).

Refresh what aisignoff wrote into the repository for agents and pull requests:

```bash
aisignoff guide --agents-md                              # the pointer in AGENTS.md and CLAUDE.md
aisignoff guide --skills                                 # only if the repository keeps the skills
aisignoff template --out .github/PULL_REQUEST_TEMPLATE.md  # in the organisation's .github repository
```

Pin an exact version (`aisignoff==1.0.0`) and raise it on purpose: a 1.x release may change levels under **Levels** ([contract 1.5](contract.md#s1-5)).

## 9. Compare the results

At the same commit as in step 1, with 1.0.0:

```bash
aisignoff report --json --landed > /tmp/aisignoff-after.json
python scripts/compare_reports.py /tmp/aisignoff-before.json /tmp/aisignoff-after.json
```

`scripts/compare_reports.py` is in the source repository of aisignoff. It lists the lines whose levels or findings changed. Look up each change in the **Levels** entries of the [changelog of 0.x](changelog-0x.md) between your release and 0.67.0. Where a review lost its coverage, review the content again or record a review of the commit. Run `aisignoff gc` only after that: it deletes records that cover no line today.
