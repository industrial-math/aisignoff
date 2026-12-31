---
search:
  exclude: true   # an archive page: keep it out of the site's search
---

# Upgrading, older steps

These are the upgrade notes of each 0.x release, as they stood before 1.0. They are an archive: commands and options here are those of the release a section names. To upgrade a repository to 1.0, follow [Upgrading to 1.0](migrating.md), which collects what still applies.

Check the [changelog](changelog-0x.md) for **Breaking** changes before raising the version your workflows pin. Every line is worked out from the whole history on each run, so a release that changes how a line is read can change the levels of existing lines; the changelog says when.

For a jump from before 0.37, see [To 0.37](#to-037) for AI reviews stored in commit messages. For an upgrade from 0.46 or earlier, save a report at a fixed commit before changing the pin. Then check folder moves and badges, compare the line results at the same commit, and update the check of pull requests. The sections below are newest first. Historical commands apply only to the release named by their section.

## To 0.68.1

Nothing to do: `lint` adds a note where a landed pull request lacks a level, and fails where it failed before.

## To 0.68

Nothing to do in most repositories: levels, exit codes and JSON output don't change.

- **A script that searches the text of messages** for "aisignoff" as a word, such as "a newer aisignoff", looks for
  "AIsignoff": the name is written so in prose. The prefix of a message (`aisignoff lint: ...`), the command, the
  package, files, keys and environment variables stay `aisignoff`.
- **The section in `AGENTS.md`** says AIsignoff now: run `aisignoff guide --agents-md` to update it, and
  `aisignoff guide --skills` to refresh Claude skills written by an earlier release. The old text still works.
- **If you plan around a deprecation,** count three months from the 1.x release that deprecates a feature: 2.0.0
  doesn't remove or change it earlier ([contract 1.3](contract.md#s1-3)).

## To 0.67

Nothing to do in most repositories: levels don't change, and `lint --strict` fails in one case less. The
[contract](contract.md) promises less than before (read [Compatibility](compatibility.md) again if you rely on it),
and the reference pages now say what the commands do:

- **A script that reads `report --tree --json`** takes a file's `levels` as counted values and its `declaration` as
  declared, and doesn't rely on the order of `children`.
- **A repository that relies on a run giving the same record everywhere** pins Python as well as git.
- **A script that reads the badge labels of static mode** looks for the suffix ` (static)` instead of
  ` (self-declared)`, or reads `"mode"` of `--json`.
- **A CI step that relied on `lint --strict` failing** for a commit that declares levels in the ignore-revs file
  reads the notes of `lint` instead, or keeps that file to reformatting commits.

## To 0.66.2

- **Give every `min-tier` of a gate file as an integer of 0 or more.** A negative one, also in a table by review level,
  makes the gate file unusable, as a negative `tier` does since 0.66: Candidate is `1` for the repository's own file,
  and `2` in every repository that inherits it from the organisation. Write `0` instead; it asks for the same.
- **Read exit code `2` from `gc` where it can't delete entries without changing others.** It was `1`. Nothing is
  deleted, as before: delete the entries it lists by hand.

## To 0.66

- **Give every `tier` of a ranking as an integer of 0 or more.** A negative one makes the gate file unusable: Candidate is
  `1` for the repository's own file, and `2` in every repository that inherits it from the organisation. Only a rule
  with a negative `min-tier` accepted such a model. Remove the model or effort from the ranking to keep it out, or give
  it a tier of 0 or more if it may write.

## To 0.65

- **Use one form for the generation in a pull request template.** `pr-body --model` stops with exit code `2` where the
  template has G boxes and also fills in an `AI-Generation:` or `Assisted-by:` line. It ticked the model's box before,
  and the check could read another model from the line. Remove the lines or leave their values empty.
- **Close every code block and comment of a template that bots use.** `pr-body --responsible` and `--bot` stop with exit
  code `2` where an unclosed one would hide the `Responsible person` line from the check. They printed it there before.
- **Read the exit code of `gc`.** It is `1`, with nothing deleted, where deleting the tables would change another setting
  or entry of `SIGNOFF.toml`. Delete the entries it lists by hand. `gc` also leaves the blank lines around a deleted
  table now. In a string over several lines, it had removed blank lines, which could change a setting such as the review
  folder: compare `SIGNOFF.toml` with its version before the last `gc` if it has such a string.
- **`report --tree` and `report --html` stop with exit code `2` at a file more than 200 folders deep.** They crashed at
  some depth before. Use `report` or `report --json`, or exclude the path.

## To 0.64

- **Give `--landing-branch` the branch's name without its remote.** `--landing-branch origin/main` now gives both results
  `2` where `origin/main` was fetched. It took a local branch named `origin/main` before, if there was one. Write `main`,
  or `refs/heads/origin/main` for a branch with that whole name. Such a local branch no longer stands in for the fetched
  default branch, so `lint` and `check-pr` can report what they missed.
- **End the last line with a line feed, `\r\n`, or nothing.** A carriage return alone at the end of a description is
  part of the last line's value, so `Human-Review: H1` followed by one is an invalid level. At the end of
  `.git-blame-ignore-revs` it stops every command with exit code `2`. Landed commit messages are read in the same way.
  Git writes a line feed at the end of a message, unless told to keep it as it is.
- **Write `SIGNOFF.toml` with `\n` or `\r\n` line ends.** `lint` accepted a lone carriage return as one, which is no
  valid TOML. The check before the merge refused the file already.
- **Keep a file at the path of `.git-blame-ignore-revs`.** A folder there that holds files, or a file that can't be read,
  now stops `lint` and the reports with exit code `2`. They took it for a missing list.
- **Leave the AI review out of a description in every form.** `- **AI-Review:** A2` in a list or with the key in bold now
  fails the check, as the plain line does, and so do `AI-Reviewed-by` and `AI-Review-Report`. Record the review with
  `aisignoff attest`. `A0` and empty fields stay fine.
- **Commit before `attest --self` in a repository with a file named `HEAD`.** The command recorded the committed content
  there although the file was edited. Check such records: the named content has to be the one that was reviewed.

## To 0.63

- **End the lines of `.git-blame-ignore-revs` with a line feed.** A carriage return inside a line now stops every command
  with exit code `2`. The check before the merge read such a line as one entry, and a checkout as two. `\r\n` line ends
  are fine. A pull request that corrects the file passes.
- **`pr-body --model` stops with exit code `2` where the template has no place for a model.** It printed the template
  without the name before, with a note. Run it without `--model` and add `AI-Generation` and `Assisted-by` lines by
  hand, or give the template an `Assisted-by:` line, or a box **Other:** between its G and H boxes.
- **Review landed content.** A pull request that records a review of a file's content fails if the file never had this
  content on the default branch. The record counted for no line, with a warning, and could cover the change that brought
  the content later. Review a change before it lands with `attest --self`, and a landed file as the default branch has
  it. Landed records are read as before.
- **Leave the AI review out of the description of a review-only pull request too.** Such a description needs no
  declaration, and what it said of an AI review was dropped without a word. An `AI-Review` line above `A0`, a filled-in
  `AI-Reviewed-by`, `AI-Review-Report` or `AI-Review-Findings` line, or a ticked A1-A3 box now fails the check, as in
  every other pull request. Record the review with `aisignoff attest`.
- **An A2 or A3 review by the model that wrote the change is refused at every effort.** `GPT-5.5 (OpenAI)
  [effort=xhigh]` passed as another model than `GPT-5.5 (OpenAI)`. Record it as A1, or have another model review the
  change. Landed records are read as before.
- **`badge --commits` counts A0 for every change without `[history]`.** It read the record files of the review folder
  there, which are inactive in static mode and without a `SIGNOFF.toml`. With `[history]`, nothing changes.
- **`badge --commits` stops with exit code `2` on an ignore-revs entry that names no commit,** and writes no badge. It
  printed a warning before. `lint` fails on the same entry: remove it, or give the full hash of the commit that landed.
- **Set a UTF-8 locale where a name on the command line isn't ASCII,** such as `LC_ALL=C.UTF-8`. In a locale that
  can't decode it, every command now stops with exit code `2`, and `check-pr` gives both results `2`. `annotate`,
  `attest` and `correct` did so already. `--author`, `--model`, `--effort`, `--responsible` and `--title` took escaped
  bytes for the name. The names of committed files need no such locale.

## To 0.62

- **Pass the fetched target to `check-pr`, not a local branch that is ahead of it.** If `origin/main` exists, `--base`
  must be its tip, with and without `--landing-branch`. Without the option, commits of your local `main` that you
  haven't pushed counted as the target, and a change of the settings among them went unseen. Use
  `--base origin/main` after `git fetch`. Where `origin` is your fork, bring its `main` up to date first. `aisignoff
  guide` briefs the same commit.
- **`protect` stops with exit code `2` where it can't compare.** That is a `--base` that is both a tag and a branch, and
  one that is the commit of `HEAD`. Both passed with "No protected changes" before. Pass the target's full hash or
  `refs/heads/main`, and skip the command where nothing was committed on the branch.
- **Pass `--author` to `check-pr` on every host.** Only GitHub Actions required it. Elsewhere, a missing author let a
  bot's pull request pass without its responsible person. Without the option, both results are now `2`. Take the login
  from the event or the host's API, and give your own in a local check.
- **A description with a NUL byte stops the check.** Both results are `2`, and `diff --declare-from` stops too. Git takes
  no such commit message.
- **Write the report of a new AI review as git tracks it, or as a complete link.** `AI-Review-Report` (and
  `attest --report`) no longer takes an absolute path, `./reviews/r.md`, `reviews/../reviews/r.md` or
  `reviews/r.md/`, nor a path outside the project folder, nor a link without a host such as `https://?draft`. The
  message gives the spelling of a path. Correct the records of open pull requests; landed ones are read as before.

## To 0.61

**The pull request mode of `lint` is gone.** [`check-pr`](commands.md#check-pr) is the one check of a pull request, and [`protect`](commands.md#protect) shows its protected changes alone. `lint` with one of the old options stops with exit code `2` and names this section. Plain `lint`, `--strict`, `--max-files` and `--landed` stay as they are, and so do the levels of everything that has landed.

| Before | Now |
|---|---|
| `lint --declare-from FILE --base REV` | `check-pr --declare-from FILE --base REV --topic TOPIC` |
| `--topic` (not needed) | the tip of the pull request's branch, always: `github.event.pull_request.head.sha` on GitHub, `HEAD` in a local checkout of the branch |
| `--preview-topic REV` | `--topic REV --preview-topic REV`, when the merge preview is checked out |
| `--author NAME` | the same; required on GitHub Actions |
| `lint --declare-from FILE` without `--base` | pass `--base origin/main` (your default branch) |
| `--allow-protected-change` | no counterpart: see below |
| `report --declare-from FILE --json` | `candidate.report` in the output of `check-pr` |
| `pull_request.applies` in that JSON | gone: `check-pr` judges every pull request it is given. Read `candidate.status`; `candidate.report` is missing after an early refusal |
| `report --declare-from FILE`, as text, Markdown or HTML | `report` without it, or `diff BASE --declare-from FILE`, which stays |
| the exit code `0`, `1` or `2` | the same, for Candidate |
| the text output | JSON: add `\| jq -r .candidate.output` |

What the check decides changed too:

- **Nothing allows a protected change in aisignoff any more.** `check-pr` reports it as Protection `1` and judges the rest. The host's ruleset decides who may merge it: require the Protection check, and give the maintainers a bypass for it. Without that rule, anyone who can merge can change the policy. Check that the bypass doesn't cover Candidate or other checks ([Requiring and overriding results](protection.md#requiring-and-overriding-results)).
- **Maintenance pull requests of their own aren't required any more.** A change of the gate, the review folder or the mode may come with code.
- **The proposal's own gate and configuration count.** `lint --base` used those of the target. A pull request that lowers a minimum passes Candidate with the lower one, and one that corrects a broken gate file passes too. Before, only a commit to the default branch could correct it.

**In the workflow,** replace the step with the one of the [example](ci.md#github), or copy [`signoff-proposal.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-proposal.yml), which shows both results as separate checks. Change the required checks on the host when the new ones have run once. Keep the old pin until then: an old workflow with the new release fails with exit code `2`.

**A pull request into another branch** passed `lint` with a note that it declares nothing. `check-pr` judges it against the branch you name. Run it only for pull requests into the default branch (`branches: [main]` under `pull_request`), and it runs when a stacked one is retargeted.

Set `GIT_HOST` in the trusted runner configuration (`github` if unset), and don't let the proposal choose it or the `--protect-path` list.

## To 0.60

- **`check-pr --topic "$GITHUB_SHA"` is refused in a `pull_request` run.** That commit is GitHub's merge preview. It
  contains the target even when the branch doesn't, so the check passed without a sync. Pass
  `github.event.pull_request.head.sha` as `--topic`, and as `--preview-topic` too if the job checks out the preview.
  The example workflow does.
- **`check-pr` refuses a name that is both a tag and a branch.** Git takes the tag, so the check could judge an old
  commit. Pass full hashes in automation, or qualified names such as `refs/heads/main`. `--landing-branch` takes
  `refs/heads/NAME` too.
- **Name the vendor where a ranking has the same model and version of two.** `Assisted-by: Nova 2` fails when the
  ranking has `Nova 2 (Hi)` and `Nova 2 (Lo)`, and so does a reviewer's name. The first entry counted before.
  `pr-body --model "Nova 2"` stops with exit code `2` if the template has a box for each. Write `Nova 2 (Hi)`.
- **A remote URL without a host stops the check.** `https:///github.com/o/r.git` has a slash too many. It was read as
  a local path, and the organisation's default gate was skipped. Correct it with `git remote set-url`.
- **A landed message that gives the generation twice fails `lint`, whatever else it declares.** Two ticked G boxes
  passed if an `AI-Generation` line gave the higher of the two. Add a `[[commits]]` entry that gives the generation of
  the commit that `lint` names, as [for other declaration errors](history.md#correcting-a-commit).
- **A carriage return too many makes a level invalid before the merge as well.** A line that ends in `\r\r\n` passed
  the check and failed once landed. Ordinary `\r\n` line ends are fine.
- **`check-pr` without `--landing-branch` reads the target's `default-branch`.** If `origin` or GitHub's event names
  another branch with another tip, both results are `2`. Pass `--landing-branch`, or correct the setting.
- **A description that isn't UTF-8 text gives both results of `check-pr` `2`.** Protection was judged on its own
  before. Run `aisignoff protect` where you need its result without a description.
- **`aisignoff guide` no longer takes the target from the checkout's `default-branch`.** It briefs the branch that
  `origin` or the CI event names. If it says that the target is unknown, run `git remote set-head origin --auto` or
  pass `--base`.

## To 0.59

- **Give the report of a new AI review in `AI-Review-Report`.** `AI-Reviewed-by` of a new record entry names the
  reviewing models only. A path or a link there now fails the check, and so does an A2 or A3 entry without the new key.
  Change `--ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/pull14.md"` in scripts and prompts to
  `--ai-reviewed-by "GPT Sol 6.2 (OpenAI)" --report reviews/pull14.md`. In the open pull requests, move the report of
  each record entry into the key. Landed records need nothing and keep their levels.
- **Name the reviewing model of every new A1 too.** A vendor alone (`Anthropic`), a self-check or a report's path names
  no reviewer, and the check fails. An A1 without a reviewer passed before, also a gate with a `min-tier`.
- **Name a reviewing model without a slash**, as `Claude Opus 5.5 (Anthropic)` instead of `anthropic/claude-opus-5.5`.
  If a `[[model]]` of your gate has a slash in its name or vendor, rename it there first: no review can name it now.
- **Raise the pin before the first record with the new key lands.** Earlier releases stop at the unknown key with exit
  code `2`. Set `requires-aisignoff = "0.59"` in `SIGNOFF.toml` so that they say why.
- **Delete a record that stores a hash of the wrong length in a pull request**, if one has landed. `lint` stops on it since
  0.58, and the check now lets a pull request delete it. `badge --commits` no longer counts its review, and stops on an
  ignore-revs file with such a hash, as `lint` does.

## To 0.58

- **A symlink or binary file changed in whitespace only is a changed unit.** Its old review no longer counts for the
  proposal. A gate that needs an AI review of the path now asks for one of the new content. Landed levels do not change:
  the report already gave such a unit to the commit that changed it.
- **`pr-body --model` needs the version.** A name without a version no longer ticks a box that has one. It goes into
  the box **Other**, which a gate with versions in its ranking refuses. Pass the version that wrote the change, such as
  `--model "Claude Opus 5.5"`.
- **Stored hashes must have the length of the repository's object format.** In a SHA-256 repository, replace a
  40-digit hash in `SIGNOFF.toml`, a record file or the ignore-revs file by the full one, which the message prints. It
  stopped with an internal error before, or counted for nothing. It is a configuration error (exit code `2`) now, and so
  is a 64-digit hash in a SHA-1 repository.
- **A gate that asks for a tier needs a ranking.** Earlier releases let every model pass such a rule. `aisignoff init`
  wrote one (`min-tier = { A1 = 0, A2 = 2, A3 = 2 }`) next to a ranking in comments. If neither
  `.github/aisignoff-gate.toml` nor the organisation's default has a `[[model]]`, the check of every pull request now
  stops. Before you raise the pin, commit the correction to the default branch: add the ranking, or set `min-tier = 0`
  and `tier-diff = 0`.
- **An effort stands once in a `tier` table.** A table with both `high` and `High` is refused. The last one counted
  before.
- **A review pull request opened by a bot names its responsible person.** It declares no levels, and the check also
  skipped the line `Responsible person: @login`. Add it to the description, or write the description with
  `aisignoff pr-body --responsible LOGIN`.

## To 0.57

1. **Name the default branch where `lint --base` can't find it.** The check takes the name from `origin` or GitHub's event, then from `default-branch` in the target's `SIGNOFF.toml`, then guesses `main` or `master`. With a guess, a `--base` outside that branch now stops with exit code `2`; it used to pass as a stacked pull request. Run `git remote set-head origin --auto` after the fetch, or set `[history] default-branch`. If `origin` and the setting name different branches, correct the setting.
2. **Pass `--topic` to `check-pr`.** It is required now: give it the tip of the pull request's branch as the host names it, not the checkout's `HEAD`. Where the job checks out a merge preview, also pass `--preview-topic` with the same commit. The example workflow already passes the topic.
3. **End `AI-Reviewed-by` of new A2 and A3 entries with the report.** The last comma-separated item is the path or link of the report, alone, after the reviewing model: `"GPT Sol 6.2 (OpenAI), new session, reviews/pull14.md"`. A note after the report, or a sentence around the path, fails now. In a list, the report no longer counts as a second reviewer. Correct the open pull requests whose check fails; landed records need nothing.
4. **List a reformatting commit after it has landed.** A pull request whose new ignore-revs entry names one of its own commits, or a commit inside a merged branch, fails now. Land the reformatting, then add the hash of its merge or squash commit in a follow-up. Entries that are in the target's list already stay valid. When you adopt history, the existing list takes effect, so each of its entries must name a first-parent commit.
5. **Correct a `[review] dir` that spells the project root**, such as `"./././"`. Earlier releases read it as no folder; it is a configuration error now. Write the folder's name, or `""` for none. If such a value has landed, `lint` names its commit: correct the setting on the default branch, then set `ai-reviews-since` to the commit that corrected it or a later one. This resets the AI reviews recorded up to there.
6. **Expect the full namespace in `comparison.repository`** of `check-pr` if your CI compares it. For a GitLab project in a subgroup the second item is now `group/subgroup`, not `subgroup`. Repositories on GitHub keep their value.

## To 0.55

`[history] review-dir-at` has been removed. Configurations that still contain it are rejected. Before upgrading, inventory every mapping and save reports, badges and `gc --dry-run` using the previous release. Retain that version until migration is complete. A mapping could replace a **readable** historical folder as well as an unreadable one, and that substituted folder could remain active through later commits and moves. While still pinned to the old release, set `ai-reviews-since` to a readable latest default-branch first-parent commit and remove the mapping together in one isolated, trusted maintenance change. Land that change before upgrading: the new release rejects a target configuration that still contains the key. This resets all AI review credit **and findings** recorded through that cutoff; generation and human review history are unchanged. An earlier cutoff requires auditing every affected transition, subsequent folder activation and move: a previously reset review can become active again if the reconstructed chronology differs. Compare reports before and after, and re-record reviews deliberately if needed, preserving groups and order. The reset is protected maintenance.

## To 0.53

The following instructions apply to 0.53 and 0.54 only; the mapping was removed afterwards.

A maintainer can repair an unreadable historical `SIGNOFF.toml` without rewriting Git history. Set `requires-aisignoff = "0.53"` and add a protected `[history] review-dir-at` entry for the full first-parent hash and the review folder active after that commit. In a SHA-256 repository, use `requires-aisignoff = "0.53.1"` for the 64-digit hash. Use `""` if no folder was active. Audit the historical files and folder moves first: this choice can change review recording dates, findings and resets. Use an isolated maintenance change and a trusted `--allow-protected-change` check. If the target configuration itself is unreadable, a maintainer must repair it on the target branch.

For the HyperCloud.jl incident, history was enabled with the default folder and no record files at the affected commit:

```toml
[history]
review-dir-at.1faba3c77a1185373fa181efe99f5374f9c04b47 = "reviews"
```

Compare the reports, badges and `gc --dry-run` before and after the repair where possible.

## To 0.52

If an open pull request adopts history, check that its proposed gate file and any inherited organisation default are usable before landing it. Binding lint now validates the proposed gate file.

If you still have AI reviews in commit messages from before 0.37, use the [migration script from v0.51.0](https://github.com/industrial-math/aisignoff/blob/v0.51.0/examples/migrate-ai-reviews.py) or record them anew with [`aisignoff attest`](commands.md#attest). See [To 0.37](#to-037) for how to check the resulting findings.

## To 0.50

1. **Sync each topic before CI checks it.** Fetch the current target and merge or rebase it into the topic. Run binding `lint --declare-from` with an explicit `--base` in a clean checkout. A topic or preview that was checked against an older target needs a new check.
2. **Update the pull request and dispatch jobs.** Fetch the target branch ref and topic head independently of the preview. Use the freshly fetched target for `--base` and the topic tip for `--preview-topic` when checking a merge preview. Replace `--base HEAD^1` in older workflows. Require the check after base, topic or description changes. See [CI](ci.md#pull-requests) for the workflow text.
3. **Restack when each lower pull request lands.** Sync each remaining tip when its turn comes. After a squash, replay the remaining work onto the new target. Repeat a review where the sync changes the reviewed bytes or path.
4. **Separate maintenance from ordinary edits.** Put annotation scope, mode, attribution, review-folder and gate changes in maintenance pull requests. Do the same for first adoption or removal of `SIGNOFF.toml`. Pass `--allow-protected-change` only to a trusted maintenance check that changes a protected setting.
5. **Remove proposed `self` entries for overrides.** An override holds the file at A0. Leave existing landed records in place.

## To 0.49

1. Save `aisignoff report --json --landed > /tmp/aisignoff-before.json` with the old release. After upgrading, run `aisignoff report --json --landed > /tmp/aisignoff-after.json` at the same commit with a clean work tree. Keep the report files outside the project. Run `python scripts/compare_reports.py /tmp/aisignoff-before.json /tmp/aisignoff-after.json` from an aisignoff source checkout. It lists changed G/H/A/F lines, lost or newly cleared F2/F3 and known entries that lost all coverage. Older reports only identify winning entries. Save `aisignoff gc --dry-run` before upgrading if you also want to compare eligibility for deleting records.
2. Review lost coverage and findings before running `gc`. Side-only bytes, another lifetime of a deleted or type-changed file, and copies under a reused name no longer carry content reviews. Review the landed content, or use `attest --commit` if the reviewer checked the landing diff. A dormant claim can awaken at a future exact blob match in its bound lifetime. A reset and replay may no longer recreate the claim.
3. Run `aisignoff lint`. If a human content review matches several file sequences, replace the ambiguous entry with an attestation under an unambiguous current name or a commit target, after verifying the review. `gc` leaves the ambiguous entry for manual repair.
4. Check open review pull requests. A commit review follows Git's commit and origin path, so a duplicate origin can reach several current files. A nested project only receives credit from origins inside it at the commit. The gate checks the current names. Existing record files stay readable and the first run rebuilds the old blame cache automatically.

## To 0.48

1. Land a review-folder reconfiguration or a switch from static mode to history on its own. To move the folder, move every file to the same relative path in a separate empty destination and change `[review] dir` in the same commit. Preserve type, mode and bytes. To disable the folder, leave its files in place. To re-enable it or adopt history, start with an empty folder. Run these changes without `attest --self`.
2. Recheck past folder moves that changed the relative name, type, mode or bytes, or used a pre-populated or overlapping destination. Their records may have a new recording date. That can change `self` coverage, findings order and the effect of `ai-reviews-since`.
3. Refresh the commit badge. It now uses the same landing population as the PR summary and consults the original records under the folder active at each commit. Update readers of `pull_request.AI-Review-Findings` to handle a severity or `none` even when `AI-Review` is `A0` and reviewers are empty.

## To 0.46

The sync rule in item 1 applied in 0.46. For a current workflow follow [To 0.50](#to-050). The coverage rules in items 3 and 4 were refined in [To 0.48](#to-048) and [To 0.49](#to-049).

1. **Take the default branch in where both touch a file.** A pull request that modifies, deletes or renames a file which the default branch renamed or deleted since the branch started fails the check before the merge, whether or not a review names the file; so does one that changes a protected file (the gate file, the ignore-revs file, `SIGNOFF.toml` with a protected setting) which the default branch changed too. Merge or rebase the default branch into the branch and check again; a file reviewed under its old name is then recorded again under its name there (`aisignoff attest --self`). Open pull requests that hit this need that one round.
2. **An entry with `commit` and `path` names the file as that commit had it, and only so.** 0.45 read a `path` that no file of the commit had as the name now of one of its files; 0.46 doesn't, and such an entry is an error of `lint` that covers no line (after more renames, that name could be another file's). Records that `attest --commit` of 0.43 or 0.44 wrote with a file's later name are the ones affected: run `aisignoff lint` after raising the pin, which names each (`names PATH, a file that commit didn't change`). Correct each by a commit to the default branch directly: set its `path` to the file's name in that commit (`git show --stat COMMIT` lists them), and leave the rest of the record as it is. Until then, the check of every pull request fails on it, as on any record that points nowhere.
3. **A change as a whole has the AI review of its least reviewed file.** `pull_request.AI-Review` of `report --json` and `badge --commits` now give a change the lowest review over the files in which it lands lines; a file without a `self` entry makes it A0. A badge or a script that read the highest entry shows less for a change that reviewed only some files: record a review of every file the change lands lines in where the whole should count.
4. **A review of a commit is judged by its file's name now.** The gate judges an entry with `commit` and `path` by the rules of the file's name now, as an entry without `path` and `attest --commit` already were; a file that is gone by the rules for `**`.
5. **Rules of the default branch that can't be used stop every pull request** (exit code `2`), also one that only adds a report or a permitted change of protected settings. A permitted gate change whose file sets `inherit = "required"` while the organisation's default isn't found fails (exit code `1`).
6. **The word checks read what the change declares:** a review recorded earlier by the change's writer no longer fails a change that restores its content.
7. **An earlier `SIGNOFF.toml` that can't be read stops the command** (exit code `2`) where history needs the review folder of that time, naming the commit. Run aisignoff under a Python that reads the file's TOML (CPython 3.15 for TOML 1.1).
8. **`diff --json`:** the `attested` object of a `self` entry has `commit: "self"` next to `path` and `blob`.
9. **The corpus** has two new cases (91 and 92), and case 89, which pinned the fallback of 0.45, is removed. A fork that keeps its own cases writes the manifest again with `python scripts/corpus_manifest.py`.
10. **Raise the pin** to 0.46.

## To 0.45

0.45 protects the gate file and checks the change’s own declarations. For protected changes on a current release also follow [To 0.50](#to-050).

1. **The gate file is a protected setting.** A pull request that adds, changes or deletes `.github/aisignoff-gate.toml` fails the check before the merge (exit code `1`), like a change of `exclude` or `[history]`. Commit a change of the gate's rules to the default branch directly, or let the workflow allow protected changes for the pull requests you trust: `lint --allow-protected-change`, the `allow-protected-change` input of the organisation's reusable workflow. With it, the change is still checked with the default branch's rules, and fails when the file it leaves can't be used.
2. **No pull request repairs the gate's rules.** When the default branch's gate file (or the organisation's default) can't be used, the check stops for every pull request (exit code `2`), also for one that replaces or deletes the file. Repair it by a commit to the default branch.
3. **The gate judges what the change declares.** The human review of a line a change lands is the description's, and its AI review that of the change's own `self` entries; a review recorded earlier of the same content, or a person's attestation in `SIGNOFF.toml`, no longer meets `min-human` or `min-ai` for the change. A pull request that restores reviewed content needs the declaration and the review the gate asks for, like any other.
4. **A file under an override** is judged for generation and human review only: no reviewer tiers and no `min-ai`.
5. **`attest --commit` names a file as the commit had it.** The paths and `--finding` paths of `attest --commit` are the files' names in that commit; the name now of a file the commit had under another name is refused (exit code `2`), and the message names the name to give. (Records that 0.43 and 0.44 wrote with a file's name now are errors from 0.46 on: see [To 0.46](#to-046).)
6. **The report of an A2 or A3 review is committed.** The check before the merge looks for it in the change's commits; a report only in the work tree doesn't count. Commit it before a local check, as CI does.
7. **A record that covers a line can't be deleted,** decided as `gc` decides it. A pull request that deleted such a record file passed before; delete only what `aisignoff gc --dry-run` lists.
8. **Recording a review again after `ai-reviews-since`:** an entry of a file's content keeps its `blob` and names the file by its path now ([Starting fresh](reviews.md#starting-fresh)).
9. **Prefer TOML 1.0** in `SIGNOFF.toml`, record files and gate files: what TOML 1.1 adds is read only from CPython 3.15 on, so use it only where every run of aisignoff is on 3.15 or later ([known limitations](limitations.md#supported-environment)).
10. **The corpus** has three new cases (88 to 90); the lines of the existing cases and of the runner don't change. A fork that keeps its own cases writes the manifest again with `python scripts/corpus_manifest.py`.
11. **Raise the pin** to 0.45.

## To 0.44

For a current workflow use the binding inputs in [To 0.50](#to-050). They supersede the target and checkout rules in items 2 and 7.

1. **Path rules can relax `**`.** The check before the merge judges each line a change lands with the gate's rules of its own path, and the description as a whole with the rules for `**` only when the change lands no line ([The rules](gate.md#the-rules)). A repository that put a minimum on `**` (`min-tier`, `min-human`, `min-ai`) and a looser rule after it for some paths (`docs/**`) now lets a change that only touches those paths pass with the looser rule. If the `**` rule was meant for every pull request whatever it touches, make the later rules ask the same: read your `.github/aisignoff-gate.toml` and the organisation's default, last rule first.
2. **A reviewed file the default branch renamed or deleted fails.** A `self` entry of a file that was there where the branch left the default branch and that the default branch no longer has fails the check before the merge. Take the default branch into the branch, then record the file again under its new name: `aisignoff attest --self`. Open pull requests that hit this need that one round.
3. **Rules a change leaves are checked.** A pull request that deletes `.github/aisignoff-gate.toml` fails (exit code `1`) when the organisation's default alone has no catch-all rule of each kind. Add the missing `[[develop]]` or `[[review]]` rule for `path = "**"` to the organisation's default first, or keep the file.
4. **The organisation's default and older releases.** A default that this release can't understand (a key or kind of rule it doesn't know, a higher `version`) stops the check of every pull request (exit code `2`), also of one that brings its own gate file with `inherit = false`, which 0.43 passed. Raise an organisation's default's format, or use a new kind of rule there, only once its repositories run a release that reads it. A repository that must not depend on that sets `inherit = false` in its own gate file now, by a commit to the default branch.
5. **Files under an override and `min-ai`.** A file under `precedence = "override"` is exempt from `min-ai`, and `attest --self` without paths leaves it out (and says so). A record that names such a file reviews nothing that counts; nothing needs to change.
6. **One form per description.** A pull request description that gives an axis both as a key line and as a ticked level box fails the check before the merge, also where the two agree. Fill in either the template's boxes or the "Key: value" lines, not both for one axis. Landed messages are read as before.
7. **The check reads commits.** What a change does to the review folder, and the gate file it brings, are read from its commits, not the work tree; a record file that isn't committed, also one that can't be read, no longer stops a local `lint --declare-from`. Commit before a local check, as CI does.
8. **`attest --commit --finding`** refuses a file's old and new name given together (exit code `2`): give each file once.
9. **The corpus** has a `merge_preview` step, so the runner's line in `tests/conformance/cases.sha256` changed, and so did the lines of cases 76 and 84, which use it. A fork that keeps its own cases writes the manifest again with `python scripts/corpus_manifest.py`.
10. **Raise the pin** to 0.44.

## To 0.43

These are the rules of 0.43. For a current workflow use the gate repair in [To 0.45](#to-045) and the independently fetched preview inputs in [To 0.50](#to-050).

1. **The gate's recovery is narrower.** A gate file that says `inherit = "required"` while the organisation's default isn't found (a 404, also the answer to a token that may not read it) stops the check of every pull request (exit code `2`), also of one that rewrites or deletes the gate file; 0.41 and 0.42 checked such a pull request with its own file. The way out is the maintainer's: a commit to the default branch directly, or a token that may read the default. Where the default branch's own gate file can't be used, a pull request that replaces or deletes it is still checked without it, but whether it does is decided by its own change: a branch that forked before the file broke and doesn't touch it is stopped (exit code `2`), and a replacement that can't be used either fails the pull request (exit code `1`, was `2`) with what is wrong with it ([The gate](gate.md)).
2. **Historical CI preview check.** 0.43 recognised a merge preview by its first parent, which older workflows passed as `--base HEAD^1`. Replace that invocation with the explicit target and topic tips in [To 0.50](#to-050) when upgrading the workflow.
3. **Commit the record before the check.** The check before the merge reads the record files of the review folder as `HEAD` has them: one that isn't committed doesn't count, and a note says so. Run `lint --declare-from` locally after committing what `attest --self` wrote, as CI always did.
4. **The pull request as a whole names every reviewer of its deepest `self` entries** in `report --json` (`pull_request`, `AI-Reviewed-by`), in the order of the record files' paths and their entries; a reader that took the first name as the only one reads the list.
5. **The corpus manifest** (`tests/conformance/cases.sha256`) leaves a case's `contract` out of its hash, and has a last line for `tests/conformance/runner.py`: every line changed once. A fork that keeps its own cases writes the manifest again with `python scripts/corpus_manifest.py`.
6. **Raise the pin** to 0.43.

## To 0.41

0.41 replaces the rules of 0.38 to 0.40 for a change's own review: a `self` entry names the file and the content it reviewed, and the check compares that content with the candidate. The current binding check also requires sync and clean tracked inputs as in [To 0.50](#to-050). Several reviews of one change may be recorded. The levels of landed lines change only where one commit recorded several reviews of a line (step 4).

1. **A `self` entry names its file and content.** Each `self` entry that a change adds has a `path` and the `blob` of that file as reviewed, and the check before the merge fails one whose file at the change's tip is another content, one of a file the change doesn't change, and one without `path` or `blob` ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)). An open pull request whose record has no `blob` fails: its reviewer records the review again with `aisignoff attest --self …` (one entry per file, from `HEAD`), and the old record file is deleted with git. A matching record can be committed anywhere on the topic. A new landing file with no entry has no AI review from the change, and must still satisfy the applicable gate. Records that have landed need nothing: history never reads `blob`, and the `self` entries of 0.37 to 0.40, with or without `path`, count as they did.
2. **`attest --clear` is gone**, and so is the refusal of a second review of a target. `attest --self` replaces, in the branch's record files, the entries of a file it records that name another content (also another reviewer's), and deletes a record file left without entries; a record that isn't wanted is deleted with git. Scripts that call `--clear` before `--self` call `--self` alone; `--clear` is a usage error (exit code `2`). `attest --self` refuses a file it would record that has uncommitted changes: commit first. Its output names the files it recorded (at most ten) and what it removed.
3. **Several reviews of one change** may be recorded, also of the same files: the check no longer fails two entries of the same target.
4. **The reviews one commit records count at once** ([How reviews combine](reviews.md#how-reviews-combine)): the level is still the highest, the findings are the most severe of every review that the anchor's commit or a later one recorded, and on a tie of levels within that commit the names of all its reviews of that level are shown. Before, the record files of one commit counted by their path, so a later path's review could clear an earlier path's finding. This changes the findings and names of a line only where one commit recorded several reviews that cover it.
5. **Historical gate recovery** (removed in [0.45](#to-045)): when the default branch's gate rules can't be used, a pull request that deletes the gate file is checked without it, and one whose file sets `inherit` to `false` or `true` where the default branch's says `"required"` and the organisation's default isn't found is checked with its own ([The gate](gate.md)).
6. **The corpus manifest** (`tests/conformance/cases.sha256`) hashes what a case asserts and builds, without its description and comments: every line changed once. A fork that keeps its own cases writes the manifest again with `python scripts/corpus_manifest.py`.
7. **Raise the pin** to 0.41.

## To 0.40

0.41 replaced items 1 and 2 of this section: see [To 0.41](#to-041).

0.40 replaces the rules of 0.38 and 0.39 for a change's own review by one: the review of a change is the last commit of its branch, so that it covers everything the pull request lands. The levels of landed lines don't change.

1. **The review is the last commit of the branch.** The check before the merge fails a `self` record when a commit after it changes a file outside the review folder, also a file the record doesn't name; and, as in 0.39, a record committed together with other content ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)). The message names the commit after the review and its files. An open pull request with a commit after its record fails, also when that commit left the reviewed files alone (0.38 passed it then): review the change as it is now and record it as the last commit, `aisignoff attest --clear`, then `aisignoff attest --self …`, committed together. Commits that only add to the review folder may follow, and so may a merge from the base branch that needs no conflict resolution in the change's files. A stacked pull request landed into the change before its review is covered by that review; landed after it, the review is redone.
2. **`attest --update` is gone.** A further round of review is `aisignoff attest --clear`, then a new `aisignoff attest --self …`, committed together as one commit (the removal of the old record and the new record), the last of the branch. Scripts that call `--update last` or `--update max` call these two instead; `--update` is a usage error (exit code `2`). `attest -a` still refuses a second review of a target the change has, and names `--clear`.
3. **Raise the pin** to 0.40.

## To 0.39

0.41 replaced items 1 and 3 of this section, and 0.40 the `--update` it names: see [To 0.41](#to-041).

0.39 holds a change's own review to the branch it was made on, and adds `attest --clear` for a further round. The levels of landed lines don't change.

1. **A `self` record is a commit of its own on the change's branch.** The check before the merge fails a `self` record whose commit (the last commit of the branch that changed its record file) came in with a merge, such as the review of a stacked pull request merged into its base branch, or is a merge itself; and one whose commit changes files outside the review folder, such as a record committed together with code, or a stacked pull request squashed into its base ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)). An open pull request with such a record fails until its review is recorded again: `aisignoff attest --self … --update last` or `--update max`, which writes the record in a commit of its own, or `aisignoff attest --clear` and a new `aisignoff attest --self …`. Reviewers and scripts that commit the record together with other files commit it on its own. Don't squash a branch after its review. A merge from the base branch, and the merge preview of a pull request's CI run, keep the record.
2. **`attest --self` prints the files its record covers**, against the default branch, after what it wrote. A script that parses its output reads one more line.
3. **`attest --clear`** removes the record files a branch adds to the review folder, before the merge ([A further round](reviews.md#a-further-round)).
4. **Raise the pin** to 0.39.

## To 0.38

0.41 replaced items 1 to 3 of this section (the stale check and one review of each target), and 0.40 the `--update` they name: see [To 0.41](#to-041).

0.38 holds a change's own review to what its reviewer saw, lets a pull request record one review of each target, and settles the last open points of the interface before 1.0. The levels of landed lines change in one case only (step 7).

1. **A `self` record is checked against the branch.** The check before the merge fails a change when, in the files a `self` entry covers, its diff against the base differs between the record's commit (the last commit of the branch that changed the record file) and `HEAD` ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)). An open pull request pushed to after its review fails until the reviewer reviews the change again and records the new round in the same entry (`aisignoff attest --self … --update last` or `--update max`), which gives the record a new commit. A merge from the base branch alone doesn't make a record stale.
2. **One review of each target per pull request.** Two entries that one pull request adds for the same target (two `self` entries for the same file, a `self` entry without `path` next to another `self` entry, the same for a commit named by its hash, or the same `path` and `blob`) fail the check, whatever their files are called. An open pull request with two rounds in two record files keeps one: record the later round in the first file's entry (`--update`), and delete the other record file (it hasn't landed, so the pull request may). Its report stays.
3. **`attest -a` refuses a second review of a target** that the change already has an entry for, in a record file the default branch doesn't have yet, also one that isn't committed yet. Scripts that call it twice for the same target pass `--update last` or `--update max` the second time.
4. **The migration script** (available at [v0.51.0](https://github.com/industrial-math/aisignoff/blob/v0.51.0/examples/migrate-ai-reviews.py)) omits findings on an entry when a later record names the same commit or a path it changed. If you migrated with 0.37, compare the findings with the saved report. The later record may have cleared a finding that the migrated entry restored.
5. **`lint`'s note** about landed messages that name an AI review counts only the commits that no record entry names, and is gone once the migration has recorded them all. It stays a note, which `lint --strict` doesn't fail on.
6. **Reverting a reviewed change** keeps its report: the check's message says how (`git checkout <base> -- reviews/<report>`). The rule itself is unchanged.
7. **A level followed by other whitespace than spaces and tabs is invalid.** A key line's value is read without the spaces and tabs around it, and nothing else: `AI-Generation: G3` followed by a no-break space or a form feed was the level `G3`, and is an invalid level now, also in a landed message, which fails `lint`. List the commits of the default branch that have one with `git rev-list --first-parent HEAD | while read c; do git log -1 --format=%B "$c" | LC_ALL=C.UTF-8 grep -qiP '^(AI-Generation|Human-Review):.*[^\S \t]$' && echo "$c"; done`, and correct each commit with `aisignoff correct REV -g … -H …`, in a pull request that only changes `SIGNOFF.toml`.
8. **Historical gate replacement** (recovery changed in [0.45](#to-045)). A pull request whose `.github/aisignoff-gate.toml` isn't valid, or has no catch-all rules together with the organisation's default, fails the check before the merge. A gate file that is already broken on the default branch no longer needs a direct commit: the pull request that replaces it by a valid one passes with its own rules.
9. **A remote that isn't on github.com** has no organisation's default unless `gh` is signed in to its host. A repository there that set `inherit = false` only to make the check run can drop it; `inherit = "required"` stays an error.
10. **`diff` has no `-a` and no `--ai-reviewed-by`**, and three combinations that did nothing are usage errors (exit code `2`): `report --title` without `--html`, `report --json --files` without `--tree`, and `diff --files` with `--depth`. Drop the option that did nothing from a workflow that uses one.
11. **`report --tree --json` names its root `"."`**, not after the checkout's folder. A script that read the root's `name` as the repository's name takes it from elsewhere.
12. **`requires-aisignoff`** takes `MAJOR.MINOR` or `MAJOR.MINOR.PATCH` without leading zeros or spaces: `"01.2"` and `" 1.2"` are configuration errors now.
13. **Raise the pin** to 0.38.

## To 0.37

0.37 records an AI review (A1–A3, its reviewer and its findings) in one place: a record file of the review folder. A commit message or pull request description declares the generation and the human review only, and its AI review is `A0`, as an annotation's is.

1. **The reviews that landed messages declared read as `A0` now.** `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` lines and the A boxes of the template are ignored in history, without an error; `lint` notes how many landed commits name an AI review that way. Lines whose only AI review was their commit's message lose it, and their findings level goes back to `F-` (or to what the record files give). Errors of those reviews go too: an AI review that named no reviewer, two forms that gave it differently, an invalid findings line. A message that gave nothing but `AI-Review: A0` declares nothing now, so its lines take the file-level declaration (or fail under `undeclared = "error"`, as any commit that declares nothing).
2. **To keep them, record them anew.** Use [`aisignoff attest --commit`](commands.md#attest) or the [migration script from v0.51.0](https://github.com/industrial-math/aisignoff/blob/v0.51.0/examples/migrate-ai-reviews.py) in an up-to-date clone of the default branch. Run the script with `--dry-run` first. The script can omit a finding when a later record reviews a path the commit changed, even if it covers different lines. Check the resulting findings against your saved report before committing the record. A review-only pull request must meet the current record checks. A historical entry without findings, or an A2 or A3 entry pointing to unchanged local evidence, requires a direct maintainer commit to preserve it as written.
3. **What the migration changes.** The migrated reviews share the position of the commit that adds the file. The file order controls display of tied names. Before migration each review counted at its original commit. Where a line has another review, recorded after its commit and before the migration, the migrated review now comes after it: its findings stay as that review set them where the script wrote the entry without findings, and its level and its reviewer on a tie can differ.
4. **Don't migrate what `ai-reviews-since` reset.** The script skips the commits at or before that setting: their reviews counted for nothing, and a record of them would count again.
5. **Descriptions.** Declare generation and human review only. Before the merge, an `AI-Review` line other than `A0`, a ticked A1–A3 box, or a filled-in `AI-Reviewed-by` or `AI-Review-Findings` line is an error that says where an AI review goes; an A0 box and `AI-Review: A0` are ignored, so open pull requests with the older template pass once their A boxes are unticked. Write the template again with `aisignoff template` (it has no AI review section any more), in the organisation's `.github` repository too.
6. **A change's own review** is a record entry `commit = "self"`, which the reviewer adds to the change's branch with its report: `aisignoff attest --self -a A2 --findings minor --ai-reviewed-by "GPT Sol (OpenAI), reviews/pull12.md" --to reviews/pull12.toml`. It covers the lines of the commit that lands the change (the merge or squash commit), and the gate judges the change's AI review from it: the reviewer's tier and model, and `min-ai`. A pull request that changes anything outside the review folder may add only such records; a review pull request (only files in the review folder) may not use `self`.
7. **`badge --commits`** counts a change's AI review from the `self` records its commit added, `A0` without one. **`diff -a`** above `A0` is refused with `[history]`.

## To 0.36

0.36 requires full commit hashes (40 hex digits, or 64 in a SHA-256 repository) wherever a commit is stored: `commit` of `[[commits]]` and `[[attestations]]` in `SIGNOFF.toml` and in record files, `[history] require-trailers-since` and `ai-reviews-since`, and the entries of the ignore-revs file. An abbreviation is a configuration error (exit code `2`) that names the full hash. Run `aisignoff report` before and after: the levels don't change.

1. **Expand the abbreviations,** with one command per kind of file, run in the repository (each replaces an abbreviation by the full hash of the one commit that starts with it, and leaves anything else as it is):
    - `SIGNOFF.toml`:

        ```sh
        perl -i -pe 's{^(\s*(?:commit|require-trailers-since|ai-reviews-since)\s*=\s*")([0-9a-fA-F]{4,39})"}{chomp(my $f = `git rev-parse --verify --quiet $2^{commit}`); $1 . (index($f, lc $2) == 0 ? $f : $2) . "\""}e' SIGNOFF.toml
        ```

    - the record files of the review folder (`reviews/` here):

        ```sh
        perl -i -pe 's{^(\s*commit\s*=\s*")([0-9a-fA-F]{4,39})"}{chomp(my $f = `git rev-parse --verify --quiet $2^{commit}`); $1 . (index($f, lc $2) == 0 ? $f : $2) . "\""}e' reviews/*.toml
        ```

    - the ignore-revs file:

        ```sh
        perl -i -pe 's{^(\s*)([0-9a-fA-F]{4,39})\b}{chomp(my $f = `git rev-parse --verify --quiet $2^{commit}`); $1 . (index($f, lc $2) == 0 ? $f : $2)}e' .git-blame-ignore-revs
        ```

    `aisignoff lint` then names any abbreviation that is left (one that no commit or several commits start with). Commit the change to the default branch directly, before or with raising the pin: while the default branch has an abbreviation, the check of a pull request stops with exit code `2`, and a pull request may not edit a record file. An edit of a record file in place keeps its place in the order of recording.

2. **Scripts that write entries by hand** write the full hash (`git rev-parse REV`). `attest` and `correct` take whatever git resolves and write the full hash, as before.
3. **`lint --strict` fails on the fallback to the annotations** (history mode without a git work tree, or without git), as on every other warning; the warning is now on standard output with the others. Plain `lint` is unchanged.
4. *(Since 0.37 a message declares no AI review, so what this step says about an AI review that the two forms give differently no longer applies: see [To 0.37](#to-037).)* **A message with key lines and ticked level boxes** that differ on an axis is an error on that axis only, and a `[[commits]]` entry settles only the axes it gives ([Correcting a commit](history.md#correcting-a-commit)). An entry that gives only the human review no longer clears a generation the two forms give differently; and an AI review they give differently stays an error, which only [`ai-reviews-since`](reviews.md#starting-fresh) clears. Add the missing axes to the entry.
5. **Raise the pin** to 0.36.

## To 0.33

*(Since 0.37 a message's AI review isn't read: what step 3 says about the AI reviews of landed messages no longer applies. See [To 0.37](#to-037).)*

0.33 removes the `TODO` placeholder. Run `aisignoff report` before and after.

1. **Replace every `TODO` in `SIGNOFF.toml`** with a level, or delete the annotation: `"TODO"` is now an invalid level, a configuration error (exit code `2`). Commit this to the default branch directly. A `Reviewed-by = "TODO"` is an ordinary name now: replace it with the person's.
2. **Drop `TODO` from scripts and workflows:** `init -g TODO -H TODO` becomes `init --history` (the annotation is a commented example a person fills in), and `annotate … -H TODO` an `annotate` with the person's level and name, run by them.
3. **Landed commits** whose message says `TODO` keep failing `lint` as before, now as an invalid level. To start their AI reviews fresh, set [`ai-reviews-since`](reviews.md#starting-fresh); a wrong generation or human review is corrected with a `[[commits]]` entry.
4. **Raise the pin** to 0.33.

## To 0.31

*(Since 0.37 an AI review comes only from a record file of the review folder, never from a pull request's description or a commit message: what this section says about those AI reviews no longer applies. See [To 0.37](#to-037).)*

0.31 separates two [modes](signoff-toml.md#two-modes) that don't mix. **Static** (no `[history]`): the annotations of `SIGNOFF.toml` declare the files, all three levels, the AI review included; there is no gate, and the results are marked self-declared. **History** (`[history] enabled = true`): git's history declares the lines, and `SIGNOFF.toml` never declares an AI review, not even A0 ([Who writes what](signoff-toml.md#who-writes-what)); an AI review comes only from a pull request's description or a record file of the [review folder](reviews.md#the-review-folder). Run `aisignoff report` before and after.

**A repository without `[history]`** keeps its `SIGNOFF.toml` as it is, AI review lines included.

- `[[commits]]` and `[[attestations]]` without `[history]` are a configuration error (exit code `2`): they declare lines from git's history. Turn on `[history]`, or delete them (an attestation's review goes into the annotation of its file).
- `attest` and `correct` are refused without `[history]`. `annotate` writes `AI-Review = "A0"` unless given `-a`.
- The check of a pull request (`lint --declare-from`) no longer runs the gate: minimum levels (`min-human`, `min-ai`) and model tiers apply only with `[history]`. The same holds for a repository without `SIGNOFF.toml`.
- `report`, `badge` and the HTML page mark the results as self-declared; `--json` output has `"mode": "static"`.

**A repository with `[history]`:**

1. **Delete every `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` line from `SIGNOFF.toml`,** in `[[annotations]]` and `[[commits]]` (those of `[[attestations]]` were refused since 0.30). A `[[commits]]` entry left with no key besides `commit` is deleted. Commit this to the default branch directly, before or with raising the pin: the check of a pull request reads the default branch's `SIGNOFF.toml`, and stops with exit code `2` while it still has one of these keys.
    - An annotation's AI review is now A0. An annotation that gave A1–A3 (and its findings) loses them: record the review again in a file of the review folder (`aisignoff attest PATHS -a A1 --findings … --ai-reviewed-by …`).
    - A `[[commits]]` entry that set `AI-Review = "A0"` to take back a commit's AI review goes with it: that commit's own AI review, as its message declared it, counts again, with its findings, until a newer review of its lines is recorded in the review folder (`aisignoff attest --commit REV -a …`). It can't be lowered in `SIGNOFF.toml` any more. A commit whose message declared an AI review that names no reviewer (such as an A2 box of an [old template](limitations.md#records-and-messages-of-0x-releases) ticked without a model), which `lint` fails on, is settled by starting the AI reviews fresh after it ([`ai-reviews-since`](reviews.md#starting-fresh), 0.33).
    - A `[[commits]]` entry for a commit whose message gives no AI review now makes that commit's AI review A0, without saying so.
2. **Drop the AI review options from your scripts and workflows:** with `[history]`, `annotate`, `init` and `correct` refuse `-a`, `--ai-reviewed-by` and `--findings` (`init` takes `-g` and `-H` together, and no `-a` at all), and `attest` no longer takes `-g` or `--assisted-by`. `attest -H` records a person's review into `SIGNOFF.toml`, `attest -a` with `--findings` and `--ai-reviewed-by` an AI review into a record file.
3. **Raise the pin** to 0.31.

## To 0.30

0.30 removes what earlier releases still read for old repositories. What it refuses is a configuration error (exit code `2`), so settle it with 0.29 first. Commit steps 1 to 3 to the default branch directly, before or with raising the pin: while the default branch's `SIGNOFF.toml` has something 0.30 refuses, the check of a pull request with 0.30 stops with exit code `2`. Run `aisignoff report` before and after.

1. **Move the AI reviews out of `SIGNOFF.toml`.** An `[[attestations]]` entry there records a person's review only: one that gives `AI-Review`, `AI-Reviewed-by` or `AI-Review-Findings` is a configuration error. Move each such entry unchanged into a new `.toml` file of the [review folder](reviews.md#the-review-folder), committed to the default branch directly, or delete it. An entry that also gives `Human-Review` and `Reviewed-by` keeps those in `SIGNOFF.toml`, and only its AI review moves. A moved review keeps its levels, except where a review of the same lines was recorded after it: the moved one is now the later review there.
2. **Take A1–A3 out of `[[commits]]`.** A `[[commits]]` entry may set `AI-Review` only to A0: A1–A3, or `AI-Review-Findings`, are a configuration error. Set `AI-Review = "A0"` there and delete its `AI-Reviewed-by` and `AI-Review-Findings` (or delete the whole entry if it sets nothing else), and record the review with `aisignoff attest --commit REV -a A2 --findings … --ai-reviewed-by …`. (0.31 refuses that `AI-Review = "A0"` too: see [To 0.31](#to-031).)
3. **Delete the removed keys:** `[policy]` and `[history] merge-method` (removed in 0.29), and `[review] recheck`. Also delete `AI-Generation` and `Assisted-by` from `[[attestations]]` entries: they were ignored with a warning, and are now a configuration error. Correct the generation of a commit with a `[[commits]]` entry instead.
4. **Delete the corrections of commits inside a pull request.** A `[[commits]]` entry for a commit that isn't on the default branch's first-parent history fails `lint` (it was a warning), and `aisignoff correct` refuses such a commit: correct the merge or squash commit that landed it. Such an entry covers no line, so a pull request may delete it; `aisignoff gc` of 0.29 deletes them all (0.30's `gc` stops while `lint` reports them).
5. **Rename `--allow-policy-change` to `--allow-protected-change`** in your workflows; the old name is gone. Drop `--signoff` from `aisignoff attest` calls: a person's review goes into `SIGNOFF.toml` anyway, an AI review never.
6. **Delete a leftover `SIGNOFF.snapshot.json`** (written by `aisignoff freeze` up to 0.16): it is now an ordinary file, which needs a declaration. An `AIDECL.toml` is not read at all.
7. **Raise the pin** to 0.30.

## To 0.29

0.29 removes features that few repositories used. Run `aisignoff report` before and after raising the pin.

1. **Move a `[policy]` to the gate,** and delete the table. Its minimums go into the gate's `[[review]]` rules, `min-human` and `min-ai` ([Minimum levels](gate.md#minimum-levels)): `[policy] "*" = { human = "H1" }` becomes `[[review]] path = "**"` with `min-human = "H1"`. Commit the change to the default branch directly, before or with raising the pin.
2. **Remove `merge-method`** from `[history]`, and land pull requests as a merge or squash commit, which declares their lines with the description ([Merge or squash](history.md#one-owner-per-line)). Rebase is no longer supported.
3. **Release branches are gone.** `--landed` always takes `HEAD`'s first-parent history as the default branch's. On a release branch of its own, a merge that syncs from the default branch owns the lines it brings in and needs declaring like any commit; a release built from the default branch is checked as before.
4. **Reviews count in the order they were recorded,** whatever content they saw: a review of older content recorded later (`attest --at`) now counts after an earlier one, on the lines its content had ([The later review counts](reviews.md#the-review-folder)).
5. **Fewer notes.** No note for `git pull` merges with declared commits inside, nor for a pull request merged into another that declared a higher generation; a revert is noted only by its own message. Lines are owned as before.
6. **`gc` counts owners only.** A `[[commits]]` entry for a commit inside a merged pull request covers no line, so `gc` deletes it.
7. **`badge --commits`** no longer maps `AI-Verification: V0`–`V3` and `AI-Review: A-`: those axes count as `unknown`, as `lint` reads them.

Older releases: see the [documentation of v0.29.2](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md).

## Earlier breaking releases

Follow any format conversion above before installing the current release. These entries link the original release notes and identify the migration that still applies.

| Release | Upgrade action |
|---|---|
| [0.35.2](changelog-0x.md#0352) | Repair or remove record files missing `AI-Reviewed-by`. |
| [0.35.0](changelog-0x.md#0350) | Make `SIGNOFF.toml` a regular file. Review override permissions and name the responsible human in bot descriptions. Expand ignore-revs hashes as in [To 0.36](#to-036). |
| [0.34.0](changelog-0x.md#0340) | Check new records against the gate even when they cover no line. Use the responsible human in bot descriptions. |
| [0.33.1](changelog-0x.md#0331) | Expand the two history cutoff hashes as in [To 0.36](#to-036). Migrate reviews from commit messages as in [To 0.37](#to-037). |
| [0.32.0](changelog-0x.md#0320) | Recheck open findings. A shallower review can no longer clear a deeper finding. |
| [0.31.2](changelog-0x.md#0312) | Use project-relative file paths for attestation targets and migrate message reviews as in [To 0.37](#to-037). |
| [0.30.1](changelog-0x.md#0301) | Expand abbreviated commit corrections as in [To 0.36](#to-036). |
| [0.26.0](changelog-0x.md#0260) | Fetch full history for every history command, including badge jobs. |
| [0.22.0](changelog-0x.md#0220) | Fix unknown configuration keys and recheck levels where a file changed from binary to text. |
| [0.21.0](changelog-0x.md#0210) | Use Git 2.34 or later, fix unresolved history settings and update scripts that consume exit codes. |
| [0.19.0](changelog-0x.md#0190) | Place records directly in the review folder. Check findings order and use the current review workflow in [To 0.37](#to-037). |
| [0.18.0](changelog-0x.md#0180) | Move AI reviews into record files as in [To 0.30](#to-030). |
| [0.17.0](changelog-0x.md#0170) | Convert and remove `SIGNOFF.snapshot.json` using the historical unfreeze instructions in the release notes. |
| [0.16.0](changelog-0x.md#0160) | Store each review in a new file. Disable the review folder if `reviews/` contains ordinary files that need declarations. |
| [1.0.0rc10](changelog-0x.md#100rc10) | Supply findings for records at A1 as well as A2 and A3. |
| [1.0.0rc9](changelog-0x.md#100rc9) | Remove `[review] recheck`. Findings are recorded at any severity. |
| [1.0.0rc8](changelog-0x.md#100rc8) | Commit new evidence or link to a report. Update protected-settings commands as in [To 0.30](#to-030). |
| [1.0.0rc7](changelog-0x.md#100rc7) | Convert inline tags before moving to a release that ignores them. Remove `[review] reports`. |
| [1.0.0rc6](changelog-0x.md#100rc6) | Convert to format 4 using the format conversion links above. Recheck the new AI scale before migrating reviews. |
| [1.0.0rc5](changelog-0x.md#100rc5) | Validate all commit corrections, including those whose lines are gone. |
| [1.0.0rc4](changelog-0x.md#100rc4) | Check protected changes under the current target's rules. |
| [1.0.0rc3](changelog-0x.md#100rc3) | Complete descriptions for changes that land no line. Use the current binding check in [To 0.50](#to-050). |
| [1.0.0rc2](changelog-0x.md#100rc2) | Convert `AIDECL.toml` and old inline tags before upgrading. Follow the historical conversion instructions above. |
| [1.0.0rc1](changelog-0x.md#100rc1) | Use a full clone for history commands and fix unknown configuration keys. |
| [0.13.0](changelog-0x.md#0130) | Use `correct` for generation and attestation entries for reviews. |
| [0.12.0](changelog-0x.md#0120) | Check line attribution after changing to one owner per line. Update report readers for the format header and `files` list. |
