---
search:
  exclude: true   # an archive page: keep it out of the site's search
---

# Changelog 0.x

This is the changelog of the 0.x releases, up to 0.68.1, as it stood before 1.0. It is an archive: the links to other pages describe them as they are now, which can differ from what an entry says. The [changelog](changelog.md) continues it from 1.0.0.

What changed in each release. Changes that can break a workflow are marked **Breaking**; see [Compatibility](compatibility.md) for what counts.

## 0.68.1

Helps with a pull request that landed with an older message than its description. Levels, exit codes and JSON output don't change. See [To 0.68.1](migrating-0x.md#to-0681).

- **Changed: `lint` adds a note where a landed pull request lacks a generation or human review level.** On GitHub, the merge or squash commit carries the text in the merge box, which can be older than the description that the check before the merge read: a description whose H box was ticked landed with it unticked, and `lint` failed on the default branch. Where such a commit has a subject ending in "(#N)" or the template's level boxes left unticked, `lint` fails as before and adds one note line: the message may be older than the description, with the `aisignoff correct` command that repairs it. `report` and `diff` don't change.
- **Fixed: the docs warn about the merge box.** [Quick start](getting-started.md#3-configure-github), [Declare a pull request](pull-requests.md#the-check-before-the-merge) and [Set up CI](ci.md#github) say to reload the pull request page after an edit of the description and read the message in the box before merging. [Fix mistakes](fixing.md#the-merge-box-held-an-older-description) has the safe ways to merge (`gh pr merge --body-file` with the description as GitHub has it, or auto-merge) and the repair with `aisignoff correct`.

## 0.68.0

Simplifies the deprecation rule of the [contract](contract.md) and writes the name AIsignoff. Levels don't change. See [To 0.68](migrating-0x.md#to-068) before upgrading.

- **Breaking (the contract): a deprecation runs three months from the release that announces it** (D28). A 1.x release deprecates a feature as before: the docs and the changelog name the replacement or say there is none, and a note shows the use where aisignoff can see it. 2.0.0 doesn't remove or change it earlier than three months after that release. The rule was at least six months before 2.0.0 and at least one more 1.x minor release after the deprecating one; few minor releases are planned, and the period no longer depends on one.
- **Changed: the name is written AIsignoff in prose:** in the documentation, the guides, the pull request template, the messages and the HTML report (its title and the line "AIsignoff 0.68.0 · generated ..."). The command, the package, the repository, the files and folders (`aisignoff-gate.toml`, `.git/aisignoff/`), the markers, keys, hook ids and environment variables stay `aisignoff`. The section that `init` and `guide --agents-md` write into `AGENTS.md` says AIsignoff, so `guide --agents-md` updates it once.
- **Changed: the picture of the folder report** on [Reports](report.md#the-interactive-report) shows the current report. `scripts/make_report_screenshot.py` makes it for each release.

## 0.67.0

Narrows what the [contract](contract.md) promises, after two independent reviews of it, and corrects the pages that described more than the commands do. Levels don't change. See [To 0.67](migrating-0x.md#to-067) before upgrading.

- **Breaking (the contract): a refusal is promised only for input that a rule defines as invalid** (D23). An unknown command, option or value may get a meaning in a minor release, as long as every valid command line parses as before. A new key or syntax of `SIGNOFF.toml`, record files or messages needs `requires-aisignoff`, which is compared with the running release; a file that uses one without it is outside support. A minor release may add kinds of rules, keys and values to the gate file, and an organisation stages them, since its default then refuses older releases. Every command keeps to the exit codes `0`, `1`, `2`, `3` and `130`.
- **Breaking (the contract): the behaviour of 1.0.0 decides only for landed declarations and documented inputs and outcomes** (D24), not for internal errors, combinations of options that the reference doesn't specify, presentation or an order it doesn't give. Each minor release binds the published rules of its own additions.
- **Breaking (the contract): one order of exceptions** (D25). The additions of section 1.2 and the exceptions of section 10 come first; section 3 is the only other one. A patch release has fixes and what section 10 allows. A new warning that can fail `--strict` comes in a minor release, and a deprecation shows as a note. **Levels** is for fixes under section 3, **Changed** for intended changes under section 10. Each minor release has its own set of Python versions, to which a patch release may add a new one.
- **Breaking (the contract): a new major release keeps reading version 1 records and the messages of 1.x** with their declared targets, levels and findings (D26). A changed resolution is documented as a migration, instead of the promise that 2.0 resolves them as 1.x does.
- **Breaking (the contract): "same input, same result" holds for completed evaluations of the landed record with equivalent inputs** (D27). The version of Python is an input next to that of git: TOML and which characters are letters in a name follow it. The gate and the recognition of model names are inputs of the checks that `annotate`, `attest` and `correct` make before they write. Other results also depend on files, streams and host answers. Exit code `2` for an output that can't be written holds with the standard descriptors open at the start.
- **Breaking: static mode's results say *static*, not *self-declared*.** Badge labels end in ` (static)` instead of ` (self-declared)`, and the notes of `report` and of the HTML page say that the annotations declare the files and that nothing ties them to a commit, a review record or the gate. Every declaration is a claim, in history mode too; static mode only lacks what history mode adds. `--json` keeps `"mode": "static"`. Conformance case 31 is now `31-static-mode-declares-files.toml`.
- **Changed (the contract): the conformance corpus says what its runner compares**: the serialized values of each line and the joined names, that final reports must succeed, which expected status a preview step uses, and that both cache settings must agree on every file. A runner change that keeps every assertion may come in any release; a claim after a corrected case names the release that corrected it.
- **Changed: `guide` says what the check before the merge gives where the gate's rules can't be used.** For the repository's own rules, also where a required default isn't found, Candidate fails (`1`) and a pull request can repair the file; only an inherited default that can't be read or understood stops the check (exit code `2`). It said exit code `2` for all of them.
- **Changed: `lint --strict` no longer fails on an ignore-revs entry that names a commit which declares levels.** What a landed message declares is a word of history, so `lint` gives it as a note ([contract 10](contract.md#10-not-covered)). An entry that names a merge stays a warning.
- **Fixed: the JSON reference says what format 1 has.** A file's `errors` hold those of its parts that aren't advisory. `report --tree --json` has every file at every depth whatever `--depth` says, merges a folder that holds only one folder with it (`a/b`), and gives a file's `levels` as counted values next to its `declaration` as declared. Which array orders are covered is listed; a folder's `children` order isn't.
- **Fixed: the reference pages say what the commands do.** Two `[[model]]` entries for one model in the repository's gate file give Candidate `1`, not exit code `2`. With a ranking, every reviewer name of a new AI review must be ranked. `--preview-topic` that isn't the topic gives both results `2`, a preview that doesn't fit Candidate `1` and Protection `2`. The review folder is checked against the host folders of GitHub, GitLab, Forgejo and Gitea whatever `GIT_HOST` says. `template` needs an effective gate, which may have no models. `badge --weight` applies to the badges by files only. `init` without `--history` in a repository without commits leaves `lint` failing until the annotation is filled in. A required name needs a letter or digit. An empty AI review line in a description is ignored. `guide` reports an invalid `SIGNOFF.toml` and exits `0`. An upgrade can cause cache misses, not just one slower run.
- **Fixed: `attest` names a new record file with the UTC date.** It used the local date, so the name, and whether an ignore rule matched it, depended on the machine's time zone.

## 0.66.2

Settles three rules of the gate and of `gc` for 1.0. See [To 0.66.2](migrating-0x.md#to-0662) before upgrading.

- **Breaking (the check before the merge): a negative `min-tier` in a gate file is refused.** Tiers start at 0, so such a minimum asked for nothing while it read as one. This holds for one number and for the table by review level; the message names the file and the rule.
- **Changed: a negative `tier-diff` is allowed, as before, and the contract says so.** It lets a reviewer that many tiers below the writer's highest pass, and never below `min-tier`.
- **Breaking: `gc` exits with `2` where deleting the entries would change other settings or entries of `SIGNOFF.toml`.** It was `1`. `gc` couldn't do what was asked, as where the entries are written as an inline array, which was `2` already. Nothing is deleted, as before.

## 0.66.1

Corrects two messages and removes code that nothing used. Levels don't change.

- **Fixed: `check-pr` names a committed file that git can't read.** Where a file's object was missing or damaged after the checkout, it ended with an internal error (exit code `3`). Candidate is `2` now, and the message names the file.
- **Fixed: `diff` names its base where it can't apply the declaration of the change.** The messages began with `--declare`, an option that doesn't exist. Where the base is in the default branch only through a merge that `HEAD` doesn't have, the message now also says that the declaration was not applied.

## 0.66.0

Makes the [contract](contract.md) precise enough for 1.0. See [To 0.66](migrating-0x.md#to-066) before upgrading.

- **Changed: the contract text was rewritten for 1.0; behaviour changes are listed separately.** This release has one, the next entry. One definition now says what a 1.x release may change: stable observations on supported inputs. Its exceptions stand once, in [section 10](contract.md#10-not-covered). [Section 6.8](contract.md#68-the-check-of-a-pull-request) has one table of both statuses of `check-pr`, with which failure counts first and the protected paths of each host. The numbered rules have anchors.
- **Breaking (the check before the merge): a negative `tier` in a gate file is refused.** Such a model was in the ranking, but only a rule with a negative `min-tier` accepted it. The messages about `tier`, `min-tier` and `tier-diff` say "integer" now, which is what they always had to be.
- **Fixed: pages that contradicted the program or the contract.** Among them are the JSON keys of `report` and `diff`, the exit codes of `lint` and `check-pr`, what `init` writes, when a record file may be deleted, and which lines a commit of the ignore-revs file keeps.
- **Fixed: the conformance runner no longer passes on the caller's `GIT_HOST`.** With an invalid value such as `GitHub`, case 113 failed. The runner now clears every variable of [section 8](contract.md#8-environment). Its line in the manifest changed; what a case asserts didn't.

## 0.65.1

Makes the conformance corpus smaller and faster. aisignoff itself doesn't change.

- **Changed: the conformance corpus has 93 cases instead of 112.** Cases 1, 6, 11, 12, 15, 22, 25, 28, 29, 33, 34, 38, 40, 66, 74, 81 and 91 are gone: other cases pin their rules. No expected result of a kept case changed, and neither did its line in the manifest. The numbers of removed cases are never given again.
- **Changed: case 125 replaces cases 78 and 84** (a reviewed file that the default branch changed too), with one pull request instead of two.
- **Changed: case 124 replaces cases 52 and 53** (where a comment in a message closes). They could no longer fail: the line they tested was an AI review, which messages have ignored since 0.37.
- **Changed: the conformance runner forks its commands** from a process that has imported aisignoff, where the system can fork, and no longer repeats two reports at the end of a case. Its line in the manifest changed. The steps and what a case asserts are the same.

## 0.65.0

Makes `pr-body`, `gc`, the commit badge and the folder tree do what they say, or stop. See [To 0.65](migrating-0x.md#to-065) before upgrading.

- **Breaking: `pr-body --model` refuses a template that has G boxes and fills in generation key lines.** It ticked the model's box, and the check before the merge could read another writer from `AI-Generation:` and `Assisted-by:`. It now gives exit code `2` and prints nothing. Blank lines next to the boxes and templates with key lines only work as before.
- **Breaking: `pr-body` stops where the template hides the responsible person.** An unclosed code block or comment hid the line that `--responsible` and `--bot` add. The exit code is `2`, and nothing is printed.
- **Fixed: `pr-body` no longer puts the responsible person into an example.** A comment about that person inside a code block took the line, and the check of the bot's pull request failed. The line now goes below a comment outside code blocks, else at the end.
- **Fixed: `gc` keeps every line that it doesn't delete.** It removed blank lines everywhere in `SIGNOFF.toml`, also in a string over several lines. That could change the review folder and lose live reviews and findings.
- **Breaking: `gc` gives exit code `1` where it can't delete entries alone.** It compares every other setting and entry with the file before. If one would change, it deletes nothing and names the entries to delete by hand.
- **Fixed: `attest --self` replaces a stale entry beside one with blank lines in a string.** It refused such a record file.
- **Fixed: `badge --commits` finds an ignore-revs file whose name isn't ASCII in every locale.** In a C locale, it said that the file doesn't exist.
- **Breaking: `report --tree` and `report --html` refuse a path below more than 200 folders.** They ended with an internal error at some depth. The exit code is `2`. `report` and `report --json` list such a file.
- **Fixed: the report of `check-pr` gives the AI review `A0` where the description declares nothing.** It was `null`, as for a pull request that only adds reviews and has an empty description.

## 0.64.0

Fixes readers that took one name, line end or failed command for another. See [To 0.64](migrating-0x.md#to-064) before upgrading.

- **Breaking: a local branch named `origin/main` no longer stands in for the fetched one.** `check-pr` and `lint` took it for the default branch, so a protected change or an undeclared file could go unseen. The same happened to the checked out `main` beside a tag of that name. `--landing-branch origin/main` gives both results `2` where `origin/main` was fetched: give `main`.
- **Breaking: a carriage return is left out only before a line feed.** Alone at the end of a description, it is part of the last value, which makes a level invalid. At the end of `.git-blame-ignore-revs`, it gives exit code `2`. `\r\n` and a last line without a line end stay valid.
- **Levels: the same holds for a landed commit message.** A level on its last line, followed by a carriage return without a line feed, is invalid. Git ends a message with a line feed unless told to keep it as it is.
- **Breaking: `lint` reads `SIGNOFF.toml` from its bytes.** It accepted a lone carriage return as a line end, which is no valid TOML and which the check before the merge refused.
- **Breaking: an ignore-revs path that is a folder with files, or can't be read, stops `lint` and the reports.** They took it for a missing list. The exit code is `2`.
- **Breaking (the check before the merge): an AI review in a description is refused in a template's form too.** `- **AI-Review:** A2`, `AI-Reviewed-by` and `AI-Review-Report` in a list or with the key in bold passed, and were lost after the merge. `A0` and empty fields stay legal.
- **Fixed: the message of a merge preview no longer counts as a commit of the topic.** A generation in it could fail a proposal whose commits and description agree.
- **Fixed: `attest --self` refuses an edited file in a repository with a file named `HEAD`.** It recorded the committed content. A git command that fails now stops it before it writes. A carriage return in a file's name is kept.
- **Fixed: `check-pr` works in a linked work tree whose folder's name ends in a line feed.** It ended with an internal error. For a repository in a folder with a line feed in its path, both results are `2`, and the message says why.
- **Fixed: a NUL in the review folder of a landed `SIGNOFF.toml` gives exit code `2`** and names the commit. It was an internal error.
- **Changed: the contract says which inputs a stale proposal and `--landed` don't read.** A stale or dirty proposal is refused before its committed settings, records and gate are read, and `--landed` doesn't look up `default-branch`.
- **Added: conformance cases 121 to 123** for the last line of a description and of the ignore-revs file, and for the fields of an AI review in a list.

## 0.63.0

Makes review records, descriptions and the history read one way before and after the merge. See [To 0.63](migrating-0x.md#to-063) before upgrading.

- **Breaking: a bare carriage return in `.git-blame-ignore-revs` is an error.** The check before the merge read such a line as one entry and a checkout as two, so an entry could pass and then fail `lint`. Every command stops with exit code `2` now. `\r\n` line ends are fine, and a pull request can correct the file.
- **Breaking: `pr-body --model` names every model or stops.** It could tick a box in a comment or a fenced example, take the box of another version or vendor, or leave a model out with only a note. It now ticks only boxes that the check reads. If the template has no place for a model, it prints nothing and gives exit code `2`.
- **Breaking (the check before the merge): a new review of a file's content needs content that has landed.** A pull request that only adds reviews could record a file's future content, and the record then covered the change that brought it. An older landed version is enough, also when none of its lines is left. Landed records are read as before.
- **Breaking (the check before the merge): the description of a review-only pull request can't hold an AI review either.** What it said of one was dropped without a word. It now fails, as in every other pull request. An empty description, `AI-Review: A0` and an untouched template stay legal.
- **Breaking (the check before the merge): a model is the same at every effort.** `GPT-5.5 (OpenAI) [effort=xhigh]` counted as another model than `GPT-5.5 (OpenAI)`, so an A2 or A3 of its own work passed. Landed records are read as before.
- **Breaking: every command refuses a name that the locale can't decode.** `--author`, `--model`, `--effort`, `--responsible` and `--title` took escaped bytes for a name that isn't ASCII (`LC_ALL=C` without UTF-8 mode). They now give exit code `2`, and both results of `check-pr` are `2`, as `annotate`, `attest` and `correct` refused names before. The message asks for a UTF-8 locale. The names of committed files work in every locale.
- **Breaking: `badge --commits` stops on an ignore-revs entry that names no commit.** It gives exit code `2` and writes no badge. It printed a warning before.
- **Fixed: `badge --commits` counts no AI review without `[history]`.** Record files are inactive there, and every change counts as A0.
- **Fixed: a file named like a commit's hash no longer hides the commit's message.** A branch commit that says G3 passed under a G0 description. A commit that can't be read stops the command.
- **Fixed: `attest` refuses a file whose name isn't UTF-8.** It ended with an internal error. It now gives exit code `2` and writes nothing.
- **Fixed: `guide` works with a missing or broken `SIGNOFF.toml` in the working copy.** It briefs the target's settings, as with `--base`, and notes what is wrong with the working copy.
- **Fixed: a rename and a copy in one change are fast to check.** The deleted file was blamed again for each line that came from it.
- **Changed: the limitations name `working-tree-encoding`.** Don't set it for `SIGNOFF.toml`, the record files, the gate file and the ignore-revs file.
- **Added: conformance cases 118 to 120** for the content that a new review names, the description of a review-only pull request and the lines of the ignore-revs file.

## 0.62.0

Closes gaps in the check of a pull request that let a mistake pass. See [To 0.62](migrating-0x.md#to-062) before upgrading.

- **Breaking: `check-pr` compares with the fetched target in every form.** Without `--landing-branch`, a local default branch that was ahead of `origin`'s counted as the target, so a settings change that wasn't pushed could pass unseen. `origin`'s branch now comes first, and the local one counts only where there is none. `guide` names the same commit.
- **Breaking: `check-pr` requires `--author` on every host.** Only GitHub Actions did. Elsewhere, a missing author let a bot's pull request pass without its responsible person. Without one, both results are `2`.
- **Breaking: `protect` refuses a comparison that can't show anything.** A `--base` that is both a tag and a branch, or the commit of `HEAD`, gives exit code `2`. Both passed with "No protected changes".
- **Breaking (the check before the merge): a new `AI-Review-Report` is a complete link or the path that git tracks.** `https://?draft` and `https://:443/x` met the requirement of A2 and A3, and so did `reviews/r.md/`. A link needs a host and a valid port, and a path has no `.`, `..` or empty part and no trailing slash. A report outside the project folder is refused too. `attest --report` refuses the same values, absolute paths among them, and names the right spelling. Landed records are read as before.
- **Fixed: a stale local branch no longer hides that `origin` and the target's `default-branch` name different branches.** Both are compared by their fetched tips.
- **Fixed: a description with a NUL byte is an input error.** Git takes no such commit message. Both results of `check-pr` are `2`, and `diff --declare-from` stops.
- **Fixed: the pages say where the JSON of `check-pr` begins.** An error in the command line itself gives exit code `2` and no JSON. Missing JSON is a failure of both results.
- **Fixed: the command reference describes the placement of review records under `check-pr`.** It still said that `lint` checks it.

## 0.61.0

Leaves one check of a pull request, `check-pr`, before 1.0 freezes the commands. See [To 0.61](migrating-0x.md#to-061) before upgrading.

- **Breaking: the pull request mode of `lint` is gone.** `--declare-from`, `--author`, `--base`, `--preview-topic` and `--allow-protected-change` of `lint` are usage errors (exit code `2`) that name `check-pr` and `protect`. Plain `lint`, `--strict`, `--max-files` and `--landed` stay.
- **Breaking: `report` no longer takes `--declare-from`, `--author` and `--base`.** Use `candidate.report` in the output of `check-pr`, which has the same levels. `report --json` has no `pull_request` any more, and the one in `candidate.report` has no `applies`, which would always be `true`. `diff --declare-from` stays.
- **Breaking (the check before the merge): the proposal's own gate and settings count.** `lint --base` used those of the target. `check-pr` reports a change of them as Protection `1`, and the host's rules decide who may merge it. Nothing replaces `--allow-protected-change`.
- **Breaking (the check before the merge): a pull request into another branch is no longer exempt.** `lint` passed it with a note. Run `check-pr` for pull requests into the default branch.
- **Changed: maintenance no longer has to land on its own.** A change of the gate, the mode or the review folder may come with code. The rules for moving a review folder stay.
- **Changed: a pull request can repair a gate file that can't be used.** Only a commit to the default branch could, under `lint --base`. The messages say so now.
- **Fixed: `check-pr` no longer blames a change for the target branch's broken gate.** If the pull request doesn't touch the gate file, Candidate is still `1`, but the message says that the target branch's gate can't be used and that its maintainers have to correct it.
- **Changed: the example workflows `signoff-lint.yml` and `signoff-badges.yml` run `check-pr`.** They fail on Candidate and show a protected change as a notice. `signoff-proposal.yml` shows both as separate checks.
- **Fixed: `check-pr` says why a proposed `SIGNOFF.toml` can't be read.** Candidate only said that the comparison was incomplete.
- **Fixed: `attest --self` works in every locale.** A changed file whose name isn't ASCII ended it with an internal error where Python can't encode the name (`LC_ALL=C` without UTF-8 mode).
- **Fixed: a refused name that isn't ASCII says what to do.** Where the locale isn't UTF-8, `annotate`, `attest` and `correct` still refuse such a name of a person or a model. The message now asks for a UTF-8 locale. It blamed the encoding of the name.
- **Changed: the conformance corpus checks previews with `check-pr`.** Case 109 is gone with its rule. Cases 84, 86 and 91 expect no levels of a stale proposal, 108, 110, 112 and 115 no longer pass a flag, and 113 is judged by the gate it brings. No landed level changes.

## 0.60.0

Closes wrong passes that came from unclear inputs: which commits are compared, which model is meant and which branch is the target. See [To 0.60](migrating-0x.md#to-060) before upgrading.

- **Breaking: `check-pr` refuses GitHub's merge preview as `--topic`.** With `$GITHUB_SHA` of a `pull_request` run, the preview was compared with itself, and a branch that lacked the target passed. Both results are `2` now. Pass the tip of the branch, and `--preview-topic` where the preview is checked out.
- **Breaking: `check-pr` refuses ambiguous names.** Where a tag and a branch have the same name, git takes the tag, so `--base`, `--topic`, `--preview-topic` or `--landing-branch` could name an old commit. Both results are `2` now. Full hashes and qualified names such as `refs/heads/topic` always work, for `--landing-branch` too.
- **Breaking (the check before the merge): a model name must say its vendor where the ranking has several.** With the same name and version from two vendors, the first entry of the file counted. The name is an error now that lists the choices. `pr-body --model` stops with exit code `2` in the same case and no longer picks a vendor's box.
- **Breaking (the check before the merge): an `http`, `https` or `ssh` remote without a host is refused.** `https:///github.com/o/r.git` was read as a local path, and the organisation's default gate was skipped. The check stops with exit code `2`.
- **Breaking: `check-pr` without `--landing-branch` uses the target's `default-branch` setting.** The name from `origin` or the CI event comes first, then that setting, then `main` or `master`, as for `lint --base`. If the first two disagree, both results are `2`.
- **Breaking: `check-pr` gives both results `2` for a description that isn't UTF-8 text.** A missing file already did, and so did this one on a stale proposal. The message names the given file or standard input.
- **Levels: two ticked generation boxes stay an error next to a key line.** A landed message with an `AI-Generation` line of the higher level passed. `lint` reports it now, and a `[[commits]]` entry that gives the generation settles it.
- **Fixed: a line that ends in two carriage returns reads the same before and after the merge.** The check before the merge removed both, and the landed level was invalid.
- **Fixed: `check-pr` works in every locale.** A record, report or folder whose name isn't ASCII ended it with an internal error where Python can't encode the name (`LC_ALL=C` without UTF-8 mode).
- **Fixed: `guide` briefs the target's rules, not the ones a topic proposes.** It took the target from the checkout's `default-branch`. It now selects the branch as `lint --base` does. If the target is unclear, it says so and labels the briefing a preview.
- **Added: conformance case 117** for a generation given twice next to the other form.

## 0.59.0

Gives the report of an AI review its own key and closes wrong passes of new review records. See [To 0.59](migrating-0x.md#to-059) before upgrading.

- **Breaking: the report of an AI review has its own key, `AI-Review-Report`.** A new A2 or A3 entry of a record file needs it, an A1 may give it. It is the path of a file the change adds or changes, or a link. `attest --report` writes it, and `review_entries` in the JSON has it as `report`. `AI-Reviewed-by` of a new entry names models only: a path, a link or a name with a slash is an error. Landed records keep their levels.
- **Breaking (the check before the merge): every new A1, A2 and A3 names a model that reviewed.** With only a report's path, a vendor or a self-check, an A1 gave its level and could meet a gate's `min-tier`.
- **Fixed: a review by the writing model is never independent because of another name beside it.** The check of the entry and the check of each line now read the same names. Before, a report's path could count as a second reviewer.
- **Fixed: a pull request can delete a landed record with a hash of the wrong length.** Since 0.58.0 such a record stopped every command, and the check refused its removal too.
- **Fixed: `badge --commits` agrees with `lint` on hashes of the wrong length.** It counts no review of such a record, and stops on an ignore-revs file that `lint` refuses.
- **Fixed: `attest --self` no longer damages a record with several entries.** A repeated review could remove the wrong lines when a text in the record looked like a table. It now checks the result and writes nothing if the other entries would change. Line ends are kept.
- **Fixed: loading many review entries is faster.** Every entry was compared with all others.
- **Added: conformance case 116** for the report in its own key.

## 0.58.0

Closes older wrong passes and settles what the JSON output promises. See [To 0.58](migrating-0x.md#to-058) before upgrading.

- **Breaking: a gate that asks for a tier without a ranking is refused.** Without a `[[model]]` nothing has a tier, so a `min-tier` or `tier-diff` above `0` let every model pass. The check before the merge stops until the gate has a ranking or asks for no tier. The gate file that `aisignoff init` wrote had such a rule.
- **Breaking: a stored hash must have the length of the repository's object format.** 40 digits in a SHA-256 repository, or 64 in a SHA-1 repository, are a configuration error (exit code `2`) in `SIGNOFF.toml`, the record files and the ignore-revs file. Before, such a hash ended in an internal error or counted for nothing. Revisions on the command line stay as flexible as git.
- **Breaking (the check before the merge): a review pull request opened by a bot names its responsible person.** It needs the line `Responsible person: @login`, as every other pull request of a bot does.
- **Fixed: a symlink or binary file changed only in whitespace is a changed unit.** It kept its old review in the check before the merge, the summary and the commit badge. Landed levels don't change.
- **Fixed: `pr-body --model` without a version ticks no box with a version.** The name goes into **Other**, with a note. The boxes are matched as the gate matches names.
- **Fixed: an effort given twice in a `tier` table is refused.** `high` and `High` are one effort, and the last one counted silently.
- **Changed: `aisignoff init` writes a gate that asks for no tier.** The suggested tiers are in a comment, for use with a ranking.
- **Changed: `check-pr` is faster with many new reviews.** It reads the changed files and folder moves once, not once per entry.
- **Changed: the JSON reference is complete.** It describes AI records and human rows in `review_entries` and the missing `parts` under `precedence = "override"`. Of the object that `check-pr` prints, the verdicts, the applicability and the identity of the comparison are stable in 1.x; everything else, also its `comparison` object, may change.
- **Added: conformance case 114** for units changed only in whitespace.

## 0.57.0

Closes wrong passes and unclear input errors that were new in 0.56.0. See [To 0.57](migrating-0x.md#to-057) before upgrading.

- **Breaking (the check before the merge): `lint --base` no longer relies on a guessed default branch.** It selects the branch from `origin` or the CI event, then from `default-branch` in the target's committed settings. If the name is only a guess, or the two disagree, a `--base` outside that branch stops with exit code `2`. Before, it could pass as a stacked pull request with the settings of the change itself.
- **Breaking: `check-pr` requires `--topic`.** Without it, the checkout's `HEAD` stood in for the pull request's branch, so a wrong checkout was judged as the proposal.
- **Breaking (the check before the merge): the report of an A2 or A3 review is the last item of `AI-Reviewed-by`.** The path or link stands alone after the reviewing model. A path inside a sentence or with a note after it doesn't count, and a report no longer counts as a reviewing model. A report file that is a symbolic link is refused. Landed records keep their levels.
- **Breaking (the check before the merge): a new ignore-revs entry must name a landed commit.** An entry that names a commit of the pull request itself, or one inside a merged branch, fails. Such an entry could move lines to another declaration without a word. Entries of the target stay valid.
- **Breaking: a `[review] dir` that spells the project root is refused in every spelling.** `"./././"` disabled the review folder silently. Only `""` disables it. For a landed value, `lint` names the commit and the way out.
- **Fixed: `check-pr` reports a missing or unreadable input before a refusal.** An unknown revision, an invalid remote or an unreadable description gives `2` also when the proposal is stale or dirty, so CI doesn't ask for a sync instead.
- **Fixed: `guide --base` describes the target when the working copy doesn't load.** The settings come from the commit, and the working copy only adds a note on how it differs.
- **Fixed: an invalid remote URL is an input error, not a traceback.** `check-pr` and `lint` exit `2`, `guide` warns and `pr-body` uses its fallback. The message shows no user or password.
- **Fixed: `comparison.repository` has the full namespace.** Two GitLab projects in different groups could have the same identity. It is `null` when the remote doesn't identify the repository.
- **Added: conformance case 115** for new ignore-revs entries.

## 0.56.0

- **Added: independent proposal and protection results.** `check-pr` evaluates the proposed configuration and emits both results from one pinned comparison. `protect` reports protected changes separately. Protection covers the complete `SIGNOFF.toml`, gate, ignore files and trusted host paths when either side uses history mode; static-to-static changes are not applicable. Set the trusted `GIT_HOST` to select host paths, and see [CI](ci.md) for the trust and rollout requirements.
- **Changed: stricter proposal validation.** The split check requires a verified target and current proposal, checks new evidence and transitions, and reports unusable inherited gates. The candidate gate applies to the change introducing it. The same result includes candidate report data for consumers. Existing `lint --base` and its protection override remain available during migration; their combined behavior is not replaced automatically.
- **Fixed: legacy landing branch authority.** A first history adoption and a drifted configured branch cannot silently bypass a check against the actual landing branch.
- **Added: an optional split-check GitHub Actions example.** It exposes Candidate and Protection as separate jobs from one evaluation. Its 0.56.0 package pin works after that release is published; other hosts can run the same commands in their own CI.

## 0.55.0

- **Breaking: historical `review-dir-at` mappings are removed.** Configurations containing one are refused. Before upgrading, use the previous release to move to a readable `ai-reviews-since` cutoff and remove the mapping in isolated maintenance. A reset discards AI review credit and findings through its cutoff; see [Upgrading](migrating-0x.md#to-055).
- **Fixed: declarations in `diff` use the same interpretation.** Generation and human review flags and description input agree, static AI reviews and findings are preserved, and working estimates do not consult the gate.
- **Fixed: report counts track the affected axis.** Diagnostic wording and file names no longer decide which generation or review levels count as undeclared.
- **Changed: setup guidance.** Initial adoption is described as isolated maintenance, with agent pointers and workflow added separately; generated comments direct AI reviews and findings to record files.

## 0.54.1

- **Fixed: TOML read from history and gates must be UTF-8.** Invalid bytes now stop the check with an input error, including in an organisation's default gate. Explicit repairs of unreadable historical settings still work.
- **Fixed: inherited Git pathspec settings no longer break literal paths.** Aisignoff removes conflicting settings from the Git child environment while keeping file names literal.

## 0.54.0

- **Fixed: an AI review reset starts review-history reconstruction at the reset commit.** Earlier unreadable review-folder settings no longer block a repository whose reset commit has a readable setting. The inclusive reset, later review records, and generation and human-review history keep their meaning. Existing `review-dir-at` repairs remain supported.

## 0.53.1

- **Fixed: historical review-folder repairs work in SHA-256 Git repositories.** `review-dir-at` accepts a full 64-digit commit hash as well as a 40-digit hash.

## 0.53.0

- **Added: repair a historical review folder setting** with a protected `review-dir-at` entry, without rewriting history. See [Upgrading](migrating-0x.md#to-053) for the repair procedure.
- **Fixed: attached merge previews use the fetched target** when the guarded default-branch conditions hold, so a stale target is refused.
- **Added: conformance case 114** (historical review folder repair).

## 0.52.0

Fifth of the changes toward 1.0 that follow the core-logic review. First-parent reads are as fast as in 0.46 again, a first history adoption validates its gate, and the pre-0.37 migration example is retired. [Upgrading](migrating-0x.md#to-052) says what to do for an open adoption PR and for reviews still in commit messages.

- **Fixed: a first history adoption validates the gate it would install.** A change that creates the history-mode configuration together with a gate file that can't be used fails with exit code `1` and names the file, instead of passing and failing with exit code `2` after landing. A target that is itself invalid, or an organisation default that can't be reached, still stops the check (exit code `2`).
- **Changed: faster first-parent review reads.** `report --json` on this repository's history takes 0.88 s uncached and 0.67 s with a warm cache, against 2.7 s and 1.5 s in 0.51 and 0.99 s and 0.82 s in 0.46. File workers are reused for the first-parent reads, historical configuration lookups are batched and equivalent lines share one reduction. Results are byte-identical.
- **Changed: `examples/migrate-ai-reviews.py` is retired.** Its suppression heuristic could drop an F2 finding. A repository with AI reviews in commit messages from before 0.37 records them again with `attest`, or uses the script of the v0.51.0 tag. The messages are no longer read.
- **Added: conformance case 113** (the gate of a first adoption).

## 0.51.0

Fourth of the changes toward 1.0 that follow the core-logic review. The draft contract, the upgrade path, the role guides and the examples are reconciled with the rules of 0.48 to 0.50, and generated histories test the rules. No behaviour changes and no upgrade step.

- **Fixed: the draft contract, `docs/migrating.md`, the role guides and the examples describe the first-parent review model and the committed binding check** of 0.50. Sentences about the fork point, side-branch credit and the earlier collision rules are gone.
- **Added: `scripts/check_docs.py`,** run by a test: every command in a fenced example parses with the real parser, relative links and anchors resolve, and every **Breaking** release has an upgrade entry.
- **Added: tests on generated histories** (renames, name reuse, reverts, merge against squash, cold against warm cache, GC) and an independent table test of the H, A and F reduction. `AISIGNOFF_GENERATED=N` runs more histories.
- **Added: conformance cases 107 to 112** (byte-only `self` freshness, exact maintenance moves, isolated scope changes, a folder disabled with its files left in place, dormant bound and unbound content, a split move behind a folded preview).

## 0.50.0

Third of the changes toward 1.0 that follow the core-logic review: the check before the merge compares one committed tree with the current target, and maintenance of the settings travels alone. [Upgrading](migrating-0x.md#to-050) says what a repository's CI has to do.

- **Breaking (the check before the merge): a change into the default branch has to contain the current target tip, and binding `lint` reads a clean checkout.** The target must be reachable from the topic (a rebase or a merge of the target works). A CI merge preview must have the parents target and topic and the topic's tree, or the check fails and asks to take the target in. Dirty tracked inputs refuse a binding check; working reports, `diff` and the writers stay estimates. CI supplies the topic independently with `--preview-topic`. This replaces the path-collision rules (D13, D15) and the same-file clean-merge exception: a review of a file the target also changed has to be recorded again after the sync, and an unchanged reviewed file needs nothing. Case 84 is changed accordingly.
- **Breaking: maintenance of the scope, the mode, the attribution settings, the review folder and the gate file travels alone.** A change that alters one of them may contain only that and the files it needs (the configuration, the ignore file, an exact folder move). Otherwise it fails and names the setting.
- **Breaking: binding `lint` refuses a new `self` entry for a file that an override holds at A0.** Landed entries stay.
- **Changed: the gate judges each new claim separately,** including a new human attestation in `SIGNOFF.toml` (the H hard rules, no path minimum) and an AI entry that wins no tie. An input that can't be used or reached (exit code `2`) comes before a refusal (exit code `1`).
- **Added: conformance cases 105 and 106** (a disjoint sync; an override entry).

## 0.49.0

Second of the changes toward 1.0 that follow the core-logic review: a review's coverage follows one file's first-parent history, and a commit review follows git's origins. [Upgrading](migrating-0x.md#to-049) says what to do; `scripts/compare_reports.py` shows what changes for a repository.

- **Breaking: content reviews (a `path` and a `blob`, human and AI) cover lines only along that file's first-parent snapshots.** A blob that only a side branch had gives no credit, after a merge and after a squash alike. A file that is deleted and added again, or changed between a regular file and a symlink, starts a new lifetime: an earlier review doesn't return with the same bytes. `attest` refuses a new content claim with no such snapshot.
- **Breaking: a human `path` and `blob` claim that matches more than one lifetime of that path fails `lint`.** It earns no credit and blocks GC of that entry. Attest again under the current name, or name a commit.
- **Changed: a commit review follows git's origins.** It covers the lines the commit owns, restricted to the path the lines had at that commit, inside the project. A commit that renames a file and adds an identical copy gives both files the same origin, so a review of the original covers the copy (documented in the limitations). One function gives the target paths to coverage, the gate's path rule, `attest` and GC.
- **Changed: a `self` entry's freshness check is byte-only,** which the contract now says: a mode change or a regular file turned into a symlink with the same bytes keeps it.
- **Added: `scripts/compare_reports.py`** compares two `report --json` outputs and lists changed levels, lost or newly cleared F2 and F3 findings, and reviews that no longer cover any line.
- **Added: conformance cases** for the side-only review, a new lifetime, a duplicate origin, a nested project root and an ambiguous human claim.

## 0.48.0

First of the changes toward 1.0 that follow the core-logic review. One rule for a moved review file, one definition of the lines a change lands, and a badge that counts from the records of its time. [Upgrading](migrating-0x.md#to-048) says what to do.

- **Breaking: only an exact move of a review file keeps its recording date.** The file has to be added in the new review folder and removed from the old one in the same commit, with the same relative name, type, mode and bytes. Basename and blob guessing is gone. A record moved any other way counts as recorded anew, so coverage, reset (`ai-reviews-since`) and the order of findings can change for a history that relied on the guessing.
- **Breaking: `badge --commits` counts the lines each commit landed, with the records of its time.** The pull request summary and the badge use one landing population: a pure rename lands nothing, an added or emptied file lands a unit, an override at A0. A commit is counted from its original records in the review folder that applied then, even when GC removed them later; today's corrections, reset, exclusions and overrides still apply. Historical percentages can change.
- **Fixed: `attest --self` no longer deletes a record that is part of a folder move.** It refuses (exit code `1`) when the branch changes `[review] dir` or moves record files: folder maintenance goes in a commit of its own.
- **Changed: the pull request summary keeps the worst finding at A0.** For a change that is A0 as a whole, `report --json` gives empty reviewer names and the most severe finding of its `self` entries (`null` only when none was given). It is a summary field, never a line's declaration.
- **Added: conformance cases 93 and 94** (an exact and a non-exact folder move).

## 0.47.0

Agents are pointed to the current information instead of a copy of it. Nothing about how levels are computed changes.

- **Added: the guides brief the reader on the repository.** `guide --role dev` and `--role review` show the installed version, the target base and commit, the configuration, the review folder and the effective gate with its sources. `guide --base REV` picks a local target.
- **Added: the guide compares the installed release with the CI pin,** read from the `AISIGNOFF_VERSION` Actions variable (repository, then organisation). A mismatch is a warning (exit code 0); if the pin can't be read, the guide says why.
- **Changed: the role guides are rewritten.** The developer guide ends with `pr-body` for the description; the reviewer guide separates reading from recording an authorised review and uses the configured review folder in its examples. A test checks that the commands in the guides parse.
- **Changed: the generated agent instructions are one version-independent paragraph** that points to the live guide (between the same markers); `guide --agents-md` updates an older text. Generated skills keep the offline fallback, labelled as a snapshot of the version that wrote them.

## 0.46.0

The decisions after an independent review of 0.45.1 (GPT Astra 6.3, [report](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-12-v0.45.1-astra.md)). One rule for where the default branch and a change touch the same file: take the default branch in first. [Upgrading](migrating-0x.md#to-046) says what a repository has to do.

- **Breaking (the check before the merge): take the default branch in first where both touch a file.** A change that modifies, deletes or renames a file which the default branch renamed or deleted since the merge base fails, whether or not a review names the file: its edit would land somewhere else or nowhere. So does a change of a protected file (the gate file, the ignore-revs file, `SIGNOFF.toml` with a protected setting) that the default branch changed too, with or without `--allow-protected-change`. After the default branch is taken in, every check sees the edit where it lands. The answer is the same on the branch and in the merge preview. This replaces the rule of 0.44 for a reviewed file, and closes two cases a clean merge hid: an edit that landed on the gate file after a rename, and an edit of a landed record after the review folder moved.
- **Breaking: an entry with `commit` and `path` names the file as that commit had it, without a fallback.** A `path` that names no file the commit changed is an error of `lint` and covers no line. 0.45 read it as a file's name now, which a later rename could turn to another file.
- **Changed: the AI review of a change as a whole is that of its least reviewed file.** `pull_request.AI-Review` of `report --json` and `badge --commits` give the lowest over the files in which the change lands lines: a file without a `self` entry gives A0, and so does a change that lands no line. They gave the highest entry ("A2 100%" for a change with one of two files reviewed). The findings stay the most severe of all its entries.
- **Fixed: a review pull request's entry of a commit is judged by the gate's rules of its file's name now,** with or without `path`, as `attest --commit` judges it; a file that is gone is judged by the rules for `**`. The two spellings of one review could meet different tiers.
- **Fixed: the base branch's gate rules are loaded for every pull request** into a branch with `[history]`: rules that can't be used stop also a change that only adds a report, and a permitted change of protected settings (exit code `2`). A permitted gate file that requires an organisation's default that isn't found fails the change (exit code `1`).
- **Fixed: the word checks judge what the change declares,** with and without a ranking: an earlier review by the change's writer no longer fails a change that restores its content.
- **Fixed: an earlier `SIGNOFF.toml` that can't be read stops the command** (exit code `2`, naming the commit) where history needs the review folder of that time. It counted as no review folder, so a result could depend on the Python.
- **Added: `diff --json` gives the `attested` object of a `self` entry `commit: "self"`** next to `path` and `blob`.
- **Changed: the documentation** says that `diff --declare-from` estimates from the work tree, that the gate file is a fixed path that is only edited, and how to keep the order when reviews are recorded again after `ai-reviews-since`.
- **Added: conformance cases 91 and 92** (a file the default branch renamed; a moved review folder). Case 89, which pinned the fallback, is removed.

## 0.45.1

- **Changed: the TOML version follows the Python that runs aisignoff** (contract 4.2.8, 2.4). 0.45.0 wrote that the files are TOML 1.0 and that later syntax isn't covered. Now: TOML 1.0 is recommended, since every supported Python reads it alike, and what TOML 1.1 adds may be used where every run is on CPython 3.15 or later; an earlier Python refuses such a file (exit code `2`) and never gives another result. No behaviour changes.

## 0.45.0

The decisions after an independent review of 0.44.0 (GPT Astra 6.3, [report](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-11-v0.44.0-astra.md)). The gate's rules become a protected setting, which removes what existed because a pull request could change them. [Upgrading](migrating-0x.md#to-045) says what a repository has to do.

- **Breaking (the check before the merge): `.github/aisignoff-gate.toml` is a protected setting,** like `exclude`, `[history]` and `[review] dir`: a pull request that adds, changes or deletes it fails, and its change is committed to the default branch directly, or let through with `--allow-protected-change`. It is then still judged by the base branch's rules, and fails (exit code `1`) when the file it leaves can't be used with the organisation's default. A repository follows its rules; a pull request doesn't choose them.
- **Breaking (the check before the merge): no pull request repairs gate rules that can't be used.** The recovery of 0.38 to 0.44 and the check of every gate file a change brings are removed. When the base branch's rules can't be used (its file or the organisation's default is invalid, missing where required, not understood or out of reach), the check stops for every pull request (exit code `2`), and the message names the way out: a commit to the default branch, a newer release, or a host that can be reached.
- **Fixed: the gate judges what a change itself declares:** the description's human review, and the AI review of the change's own `self` entries that cover the line (A0 without one). Since 0.44, reviews that the record combines on a line from elsewhere counted too, so a change that restored earlier content with H0 and no review met `min-human` and `min-ai`. Those reviews still count in the record after the merge.
- **Fixed: a file under `precedence = "override"` is judged for generation and human review only,** no longer with another file's reviewer and its tier.
- **Breaking: `attest --commit` names a file as the commit had it,** for its paths and for `--finding`. The name now of a file the commit had under another name is refused, with that name; 0.43 and 0.44 took both, and one spelling could mean two files. The `path` of a landed `commit` + `path` entry is the name in that commit, and the name now only when no file of the commit had it then, so earlier records keep their meaning (contract 5.3).
- **Fixed: a pull request can't delete a record file that covers a line.** The check before the merge decides "covers no line" as `lint` and `gc` do.
- **Fixed: the report of an A2 or A3 review is a committed file** of the change; one that was only in the work tree satisfied the check.
- **Changed: the contract and the pages on reviews.** A1 is a new session that reviewed everything its record covers, so a reviewer who read part of a change names those files (levels, 4.1). A review of a file's content is recorded again after `ai-reviews-since` with its blob and the file's path as it is now (4.4.8). `SIGNOFF.toml`, record files and the gate file are TOML 1.0 (4.2.8): CPython 3.15 reads later syntax that 3.11 to 3.14 refuse, which the known limitations name.
- **Changed: the known limitations** name a copy under a file's old name: while a byte-for-byte copy of reviewed content sits at the name the reviewed file gave up, lines of the renamed file can take that review.
- **Added: conformance cases 88 to 90** (the name of a file in a commit; a record that covers a line can't be deleted).

## 0.44.0

The decisions after an independent review of 0.43.0 (GPT Sol 6.2 and Claude Opus 5.5, [report](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-11-v0.43.0-sol-opus.md)): restrictions where the default branch and a change collide, no new mechanisms. [Upgrading](migrating-0x.md#to-044) says what a repository has to do.

- **Breaking (the check before the merge): each landed line is judged by the gate's rules of its own path,** and the description as a whole by the rules for `**` only when the change lands no line, then without `min-ai`. So "the last rule that matches a file counts" holds: a later rule for a path can relax what `**` asks for a change that only touches that path. Before, the rules for `**` judged every description, and a path rule could only add to them. `min-ai` judges the lines a change adds: a change that only deletes files or lines, or only changes whitespace under `ignore-whitespace`, lands none.
- **Breaking (the check before the merge): a `self` entry of a file that the default branch renamed or deleted fails,** on the branch and in the merge preview: the review would cover no line after the merge, and the check passed without a word. Take the default branch in and record the file again; renames aren't followed.
- **Breaking (the check before the merge): the rules a change leaves are checked.** Deleting or replacing `.github/aisignoff-gate.toml` fails (exit code `1`) when the rules after it, with the organisation's default as read now, lack a catch-all rule of each kind; such a deletion passed and stopped every later pull request, also the one that restored the file. Exit code `1` is for a gate file a change brings or leaves, `2` for rules of the base branch that can't be used.
- **Breaking (the check before the merge): an organisation's default that this release doesn't understand stops every check** (exit code `2`), also of a pull request that brings its own gate file with `inherit = false`, which 0.43 checked with its own rules. The message names the organisation's file and says that a newer aisignoff is needed. An organisation raises its default's format once its repositories run a release that reads it; a repository that must not depend on that carries its own rules with `inherit = false` beforehand.
- **Breaking (the check before the merge): a description gives each axis in one form.** A level line next to a ticked level box of the same axis fails, whatever the two say: it passed before the merge and could fail after it, since the landed commit's author has an email. Landed messages keep the rule of 0.36.
- **Changed: files under `precedence = "override"` are exempt from `min-ai`.** The override declares them A0 as a whole, so no review could meet a minimum on them. `attest --self` without paths leaves them out and names them.
- **Fixed: the check before the merge reads the change's commits** for the add-only check of the review folder and for the gate file a change brings; both read the work tree. A record file that isn't committed, also one that can't be read, no longer stops the check.
- **Fixed: `attest --commit --finding` refuses a file's old and new name given together;** one silently replaced the other.
- **Changed: the contract** names section 8's allowances among the exceptions of 1.2, says which name the `path` of a `commit` + `path` entry may be (5.3), and that a review is recorded again after `ai-reviews-since` with its original target and in the original order (4.4.8).
- **Added: a merge preview step in the conformance runner,** so the corpus runs the check as CI does; cases 76, 84 and 86 use it. Cases 86 (a reviewed file the default branch renamed) and 87 (one form per description) are new. The manifest lines of the runner and of cases 76 and 84 changed.
- **Changed: `development.md` says how to run a review's evidence scripts:** from a copy outside the repository, each starting with a guard that refuses to run without its scratch folder.

## 0.43.0

The decisions after an independent review of 0.42.0 (GPT Sol 6.2 and Claude Opus 5.5, [report](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-10-v0.42.0-sol-opus.md)). [Upgrading](migrating-0x.md#to-043) says what a repository has to do.

- **Changed: the contract says what a review is compared with** (4.4.3, decision D13): the file as the change's branch has it. A clean merge at landing is git's and isn't compared, so a change lands as reviewed where the default branch and the change don't collide; a branch that takes the default branch's change of a reviewed file in has a new content of it and needs a new entry. No behaviour changes; conformance case 84 pins both halves.
- **Breaking (the check before the merge): the gate's recovery is narrower.** A gate file that says `inherit = "required"` while the organisation's default isn't found stops the check of every pull request again (exit code `2`), also of one that rewrites or deletes the gate file: a token without access gets the same answer as a default that is gone, and 0.41 let such a pull request be judged by its own rules. Where the default branch's own gate file can't be used, whether a pull request replaces or deletes it is decided by its own change, so a branch that forked before the file broke is stopped like the others; a replacement that can't be used either fails the change (exit code `1`).
- **Breaking (the check before the merge): a merge at `HEAD` is a merge preview only when its first parent is the commit `--base` names** (or the default branch's tip). A branch whose own head merges another branch is its own tip, so an edit made in that merge is compared with the review. A merge made by hand onto the base's tip still looks like a preview: the known limitations say so.
- **Breaking (the check before the merge): record files are read as `HEAD` has them.** A record file that isn't committed doesn't count, and a note says so. `attest --self` compares the index and the work tree with `HEAD` each on its own.
- **Fixed: a minimum AI review for `**` is met by a change that lands no line.** A pull request that only deletes files could neither record a review nor pass. `min-human` and the tiers are judged as before.
- **Fixed: `attest --commit --finding` keeps a file renamed since the commit.** Its entry names the file as the commit had it, `--finding` takes either name, and a file of the commit that gets no entry is named in the output.
- **Fixed: the pull request as a whole names every reviewer of its deepest `self` entries** in `report --json`, as a line does; its findings stay the most severe of all its entries, which may be another entry's. `report.md` says both.
- **Changed: `attest --self` also removes the branch's entries of files the change no longer has or no longer changes,** so a new round after a rename or a deletion on the branch needs no editing by hand. The check reports such an entry once.
- **Changed: the documents on how reviews combine** say that the anchor rule orders landed records, and that a new record of a file on a branch replaces the earlier one whatever its depth.
- **Changed: the corpus manifest** leaves a case's `contract` reference out of its hash and has a line for the runner, which gives the cases their meaning. Every line changed once.
- **Added: conformance cases 84 and 85** (what a review is compared with; a change that lands no line).

## 0.42.0

Findings on the file they are in. Nothing breaks.

- **Added: `attest --finding SEVERITY=PATH`** (repeatable) gives one file of an AI review its own findings; `--findings` stays the value for the files that no `--finding` names. With `--self` and with a review of whole files the entries were per file already. With `--commit` it writes one entry per file the commit changed, each with `commit` and `path`, and none for the commit as a whole. A commit together with a file is the finest unit of a review: lines are named in the report, not in the record. The record's format and the rules of how a line is resolved are unchanged.
- **Changed: the review guide** tells the reviewer to record each finding on the file it is in and `--findings` (usually `none`) for the rest, so that one finding no longer marks every line of a change. `levels.md`, `reviews.md` and the command reference follow.
- **Fixed: the findings of a pull request as a whole,** and of a commit in `badge --commits`, are the most severe of all its `self` entries. They were those of one entry (the deepest, the last on a tie), so a major finding in one file could be lost behind another file's entry.
- **Added: conformance case 83** pins a review that gives one file of a commit a finding and the other none.

## 0.41.0

The review of a change names what it reviewed, after an independent review of 0.40.0 (GPT Sol 6.2 and Claude Opus 5.5, [report](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-10-v0.40.0-sol-opus.md)) showed that no rule about the shape of a branch holds up. [Upgrading](migrating-0x.md#to-041) says what an open pull request has to do.

- **Breaking (the check before the merge): a `self` entry names the file and the content it reviewed.** Each `self` entry that a change adds has a `path` and the `blob` of that file as reviewed, and the check compares it with the file at the change's tip: an entry of another content fails and names the file (a push, a fix folded in under the record, a rebase or a merge that changes the file), and so do an entry of a file the change doesn't change and one without `path` or `blob`. Nothing else about a record is checked: not where it is committed, not what follows it. This replaces "the review is the last commit of its branch" of 0.40. On the default branch a `self` entry means what it meant: the lines its landing commit lands in the file; the blob is the check's reference and isn't read again. A file without an entry isn't reviewed. Landed records need nothing.
- **Breaking: `attest --self` writes one entry per file,** from `HEAD`: every file the change changes, or the ones named. It refuses a file with uncommitted changes, and replaces the branch's entries of a state of a file that is gone. **`attest --clear` is gone,** and so is the rule of one review of each target: several reviews of one change may be recorded.
- **Levels: the reviews that one commit records count as recorded at once** (contract 5.5). The findings of a line are the most severe of every review recorded by the anchor's commit or a later one, and a tie of levels within that commit names all its reviewers. Before, the record files of one commit counted by their paths, so a file with a later name could clear the finding of an earlier one. Only lines that several records of one commit cover change (conformance case 41: F0 becomes F3).
- **Fixed: a gate that can't be used is repaired by a pull request also by deleting the gate file,** or by one whose file no longer requires an organisation's default that isn't found. A default that can't be reached still stops the check.
- **Changed: the corpus manifest hashes what a case asserts and builds,** not its description or comments, so correcting a description is no change of the baseline. The contract says that the rules of the whole page prevail over a case. Cases 60, 65 to 68 and 74 to 79 are rewritten for the new rules, 80 to 82 are new.
- **Changed: the documentation.** Contract 4.4.2, 4.4.3, 5.5 and 6.7, and decision D12 with the reason the shape rule was given up; the known limitations say what a `self` entry claims (every line the pull request lands in the file) and that a sync with the default branch that changes a reviewed file asks for a new entry.

## 0.40.0

One rule for the review of a change: it is the last commit of its branch, and covers everything the pull request lands. [Upgrading](migrating-0x.md#to-040) says what an open pull request has to do.

- **Breaking (the check before the merge): the review of a change is the last commit of its branch.** The check fails a `self` record whose commit holds more than the review (files outside the review folder, or a merge), and a change with a commit after the record that changes a file outside the review folder, also a file that a record with a `path` doesn't name. Commits that only add to the review folder may follow, and so may a merge from the base branch that leaves the change's own diff as it was; one that resolves a conflict in the change is content after the review. The message names the commit and its files. This replaces the comparison of 0.38 (a later push passed when it left the reviewed files alone) and the first-parent rule of 0.39: a stacked branch landed into the change before the review is covered by the review, however it was landed, and one landed after it fails.
- **Breaking: `attest --update` is gone.** A further round of review is `attest --clear`, then `attest --self …`, committed together as the last commit of the branch: the new review stands on its own. `attest -a` still refuses a second review of a target and names `--clear`.
- **Changed: the conformance corpus.** The descriptions of cases 65 to 67, 74 and 75 follow the new rule; their expected levels and `lint` results are the same. New cases 77 to 79 pin content after the review, a clean merge from the base branch, and a stack landed before the final review.
- **Changed: the contract and the documentation.** Contract 4.4.3 and decision D12 state the rule. The known limitations say what stays a declaration: the review at the tip claims the whole change, so a reviewer who read only a stacked branch's own diff names its files or leaves the review to the pull request into the default branch. The guides tell the reviewer to commit last and the developer not to push after the review.

## 0.39.0

Where a `self` record comes from, and a way to start a change's reviews again. [Upgrading](migrating-0x.md#to-039) says what an open pull request has to do.

- **Breaking (the check before the merge): a `self` record is a commit of its own on the change's branch.** The check fails a `self` record whose commit came in with a merge of another branch (the review of a stacked pull request merged into its base) or is a merge itself, and one whose commit changes files outside the review folder (a stacked pull request squashed into its base, a record committed together with code, a branch squashed after its review). A merge from the base branch and the merge preview of a CI run keep the record. Before, such a record passed when the change hadn't moved since, and covered lines its reviewer never saw. A stacked pull request landed into its base by rebase isn't told apart from a review made there: the known limitations say so.
- **Added: `attest --clear`** removes, in the work tree, the record files that a branch added since it left the default branch, for a round that `--update` can't record (a shallower review after a deeper one) or a record the check refuses. It keeps the reports and every record the branch's start point has, and is refused on the default branch.
- **Changed: `attest --self` lists the files its record covers,** against the default branch (at most ten names), so that a reviewer who read a part of the change sees what the record claims and can name the files. The gate's check of the reviewer in `attest --self` takes the change's files from the merge base with the default branch, no longer from its tip.
- **Changed: the conformance corpus.** Cases 60 and 65 to 68 commit the review on its own, as the new rule asks; their expected levels and `lint` results are the same. New cases 74 to 76 pin the stacked landings, the rebase that stays undetected among them.
- **Changed: the documentation.** The known limitations name the rebase case, and that the check of a `self` record compares whitespace exactly, whatever `ignore-whitespace` says. `gate.md` and `ci.md` say that a gate file in the repository is the robust choice: an organisation's default depends on the hosting service and on `gh`.

## 0.38.0

The decisions after an independent review of 0.37.0 for its suitability as 1.0 (three sessions of Claude Fable 5.2, [report](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-09-v0.37.0-fable.md)). [Upgrading](migrating-0x.md#to-038) says what a repository has to do.

- **Breaking (the check before the merge): a `self` record is checked against the branch.** The check fails a change when, in the files a `self` entry covers, the change's diff against the base differs between the record's commit (the last commit of the branch that changed the record file) and `HEAD`: a review covers what it saw. A merge from the base branch alone doesn't count. Before, whatever was pushed after the review landed as reviewed. After the merge nothing can be compared any more, which the known limitations say; a stacked pull request merged into its base before its review is one such case.
- **Breaking (the check before the merge): one review of each target per pull request.** Two record entries that a pull request adds for the same target fail the check, whatever their files are called: the same file or commit twice, an entry without `path` next to another of the same commit or of `self`, the same `path` and `blob`. Before, two rounds of review on one branch were ordered by the names of their files, and `attest`'s own names put the second before the first. Landed history isn't judged, and a later pull request may review the same commit again.
- **Added: `attest --update last|max`** records a further round of review in the entry of the first: `last` replaces it (refused for a shallower review, which doesn't clear a deeper one's findings), `max` keeps the deeper review and the more severe findings. `attest -a` refuses a target that the change reviews already and names the two.
- **Levels: a key line's value is trimmed of spaces and tabs only.** A level followed by a no-break space, a form feed or other whitespace was read as the level. It is an invalid level now, also in a landed message: `lint` fails on such a commit until a `[[commits]]` entry corrects it (contract 4.3, case 73).
- **Breaking (the check before the merge): the gate file a change brings is checked.** One that can't be used (invalid TOML, an unknown key or kind of rule, another `version`, no catch-all rules) fails the change, since it would stop every later check.
- **Fixed: a broken gate file on the default branch no longer locks the check.** The pull request that replaces it by a valid one is checked with its own file, and a note says so; every pull request stopped with exit code `2`. An organisation's default that can't be reached still stops the check.
- **Changed: a remote on a host other than github.com** has no organisation's default unless `gh` is signed in to that host: the check uses the repository's gate file or the built-in rules and contacts nothing. It stopped with exit code `2` until a gate file set `inherit = false`. `inherit = "required"` is an error there.
- **Breaking: `diff` has no `-a` and no `--ai-reviewed-by`:** a change declares generation and human review only. `report --title` without `--html`, `report --json --files` without `--tree` and `diff --files` with `--depth` did nothing and are usage errors (exit code `2`).
- **Breaking: the root of `report --tree --json` is named `"."`,** not after the checkout's folder, which is no input of a result.
- **Breaking: `requires-aisignoff`** takes `MAJOR.MINOR` or `MAJOR.MINOR.PATCH` in ASCII digits without leading zeros or spaces; `"01.2"` is a configuration error.
- **Fixed: `examples/migrate-ai-reviews.py`** no longer reopens a finding that a later record cleared: it writes the entry of a commit that a later record reviews again without findings, and refuses a second run. `lint`'s note about landed messages that name an AI review counts only the commits no record names, and goes away when none is left.
- **Changed: messages.** The error for a revert of a reviewed change says how to keep its report. `gc` says to list a reformatting commit in the ignore-revs file first. A merge queue's run says that a description given with `--declare-from` is checked on its own and not applied to the lines. Messages that sent an AI review to the description are corrected.
- **Added: a manifest of the conformance corpus.** `tests/conformance/cases.sha256` lists the hash of every case, `scripts/corpus_manifest.py` writes it, and the tests fail when a case and its line differ: a change of a published case is visible. The runner clears the CI variables that change a result and refuses keys it doesn't read. The source distribution ships the cases. Five new cases (65 to 68, 73).
- **Added: the changelog's form is checked.** From this release on, every entry starts with one of the six words of contract 1.4, and a test requires it.
- **Changed: the contract.** Section 3: the known limitations of 1.0.0 belong to the baseline, the behaviour of 1.0.0 stands where the baseline is silent, and the corpus is linked at the 1.0.0 tag. A new 6.7 covers the gate file's format 1 as `gate.md` describes it, with a table of its keys and defaults. 4.3 states how a value is read and allows only notes about landed messages. 4.4: the two rules of a change above, what a commit made on the default branch directly does to a record file, and how a review is recorded again after `ai-reviews-since`. 4.5.3: what turning `[history]` off requires. 6.3: the sets of enumerated JSON values grow only with an opt-in.
- **Changed: the documentation** no longer describes the model before 0.37 in `levels.md`, `limitations.md`, `commands.md` and the older sections of the upgrading guide, and has sections on reverting a reviewed change and on commits made on the default branch directly.

## 0.37.0

An AI review is recorded in one place: a record file of the review folder. [Upgrading](migrating-0x.md#to-037) says what a repository has to do.

- **Breaking: messages and descriptions declare generation and human review only.** Their AI review is A0, as an annotation's is. `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` lines and the A boxes in landed messages are ignored, and one `lint` note counts them: lines whose only AI review was their commit's message read A0 and F- until it is recorded ([the migration](migrating-0x.md#to-037)).
- **New: `commit = "self"` in a record file** names the commit that lands the file: a pull request's merge or squash commit, and before the merge the change under check. The reviewer of a change adds the record and its report to the change's branch (`aisignoff attest --self`), and the gate judges the change's AI review, its reviewer and `min-ai` from these records. A change without one is A0.
- **Breaking: which pull request adds which record.** A change (anything outside the review folder) may add record files whose entries are all `commit = "self"`; a pull request that only adds to the review folder may not use `self`. Before, a change could add no record file.
- **Breaking: the check before the merge fails a description that gives an AI review:** an `AI-Review` line other than A0, a ticked A1–A3 box, a filled-in `AI-Reviewed-by` or `AI-Review-Findings` line. An A0 box and `AI-Review: A0` are ignored, so open pull requests with the older template pass.
- **Breaking: a message declares both axes or none.** The AI review is no axis of a message any more: "declares levels, but no AI-Review" is gone, and a message with only `AI-Review: A0` declares nothing and takes the file-level declaration. Key lines next to ticked boxes concern generation and human review only, which a `[[commits]]` entry settles.
- **Changed: reviews are ordered as records only.** The owner's review and its place before the records of its commit are gone. `ai-reviews-since` resets the record files added up to its commit, `self` ones included.
- **Breaking: `badge --commits`** counts a change's AI review from the `self` records its commit added. `diff -a` above A0 is refused with `[history]`.
- **Changed: the pull request template** that `aisignoff template` writes, and `pr-body`'s fallback, have no AI review section; the guides tell the developer to declare generation and human review, and the reviewer to add a `self` record. The signoff request workflow declares no AI review.
- **New: `examples/migrate-ai-reviews.py`** writes the AI reviews that landed messages declared into one record file, once. The migrated reviews count as recorded by the commit that adds the file, so where a line has several reviews, its findings level can differ from before.
- **The contract:** 4.2.6, 4.3, 4.4, 4.5 and section 5 with its table follow: no AI review in the grammar of messages, `self`, the two kinds of pull request, and the order of reviews without the owner's.
- **The conformance corpus:** five cases (60 to 64) for `self` records and the ignored message review. Cases 11, 23, 24, 27, 42 and 57 give the same results from `self` records; 18, 51 and 55 changed with the rules they pinned (a partial declaration, the reviewer of an A box, an AI review two forms give differently).

## 0.36.0

The fixes of an independent review of the draft 1.0 contract (Claude Fable 5.2, [report](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-09-v0.35.3-contract-fable.md)). [Upgrading](migrating-0x.md#to-036) says what a repository has to do.

- **Breaking: full commit hashes.** `commit` in `[[commits]]` and `[[attestations]]` (in `SIGNOFF.toml` and in record files), `require-trailers-since`, `ai-reviews-since` and the entries of the ignore-revs file must be full hashes (40 hex digits, or 64). An abbreviation is a configuration error (exit code `2`) whose message names the full hash. An abbreviation depended on every commit object of the clone, also one in no branch, and a record file can't be corrected afterwards.
- **Breaking: messages are read as GitHub shows them (CommonMark).**
  - A comment or a fenced block that is never closed hides the rest of the message; it counted as text.
  - A fence has at most three spaces before it, and a line indented by four columns or more is code and never declares: a template quoted that way in a commit message declared.
  - `<!-->` and `<!--->` are empty comments, and a `-->` between backticks closes a comment.
  - A fenced block or a code line ends the text of a box. A wrapped line that only starts with `*`, `#` or `-` (`**GPT-6** (OpenAI)`) continues it. A box is indented by at most three spaces.
  - A landed message that relied on the old reading can give other levels.
- **Breaking: key lines next to ticked boxes.** A message with both is an error only on the axes that both forms give differently, by level or by names. A `[[commits]]` entry settles the axes it gives, each on its own: before, any entry for the commit cleared the error, and the key lines' AI review counted. An AI review the two forms give differently stays an error until `ai-reviews-since` resets it.
- **Breaking (the check before the merge): a names line next to ticked boxes fails.** `lint --declare-from` reports an `Assisted-by`, `Reviewed-by` or `AI-Reviewed-by` line that the boxes leave unread. In history it stays ignored.
- **Breaking: `lint --strict` without a work tree** fails on the warning that history mode falls back to the annotations, as on every other warning. Plain `lint` is unchanged.
- **Breaking: only full option names.** An abbreviation such as `--decl` is a usage error (exit code `2`), so that a new option never makes one ambiguous.
- **Breaking: options that did nothing are usage errors** (exit code `2`): `report --html PATH --json` without `--tree` (it printed no JSON) and `report --weight` without `--tree`.
- **Breaking (the gate file):** `version` must be the integer `1`. Two `[[model]]` entries of one file with the same name and version are a configuration error unless both name a different vendor.
- **Fixed: the gate.** A repository's `[[model]]` entry replaces the organisation's of the same name and version also when only one of them names a vendor; the organisation's tier stayed in force. `version = 2` says that it needs a newer aisignoff, and an unknown key is named as a typo or a key of a newer aisignoff.
- **Fixed: file names under a file system encoding that isn't UTF-8.** Files with non-ASCII names were left out of every result there (`lint` passed without them). A listed file that can't be looked at is an error (exit code `2`), never skipped.
- **Fixed:** a pull request may delete a landed record file that isn't UTF-8, as one that can't be read. A NUL in a string of `SIGNOFF.toml` or of a record file is a configuration error (exit code `2`), not an internal error.
- **The contract:**
  - **The default branch (9):** it moves only by the hosting service landing a pull request, or by a commit on its tip. A merge pushed from a clone whose first parent isn't the branch's previous tip gives the lines of the pull requests it skips to itself; aisignoff doesn't detect that.
  - **The grammar (4.3)** states the CommonMark rules and where the code is simpler, which lines are level lines, and exactly which word `Model` names the reviewer.
  - **Inputs (2, 8):** uncommitted content is read with the repository's own configuration, so a filter that only the user's configuration defines isn't applied. The table of variables names what the gate reads (`gh`, the tokens). The preview's exceptions are the same list as the known limitations'.
  - **The baseline (3)** includes the reference pages that other sections name, and says how a difference between a page and the code is fixed. 1.6 names what CI tests.
  - **The gate (10):** the catch-all rule is the literal `path = "**"`; which `[[model]]` entry counts between the two files belongs to format 1.
- **Docs:** `report.md` describes `kinds` and `diff`'s `note` as the code gives them. `commands.md`: `template` has no `--model`, `init` takes the AI review options, the folders of `badge --out` and `guide --skills`. `levels.md` names the anchor as the deepest review that gave findings. The gate's tier guideline counts a higher tier as more capable, as the ranking does. `reviews.md` names the reviewer of a tie of human reviews as the contract's table does.
- **The conformance corpus:** eleven cases (48 to 58) pin the grammar's rules, key lines next to boxes, the tie of human reviews, a landed record without findings and several entries for one commit.

## 0.35.3

- **aisignoff is independent of the group that maintains it.** The docs and the contract no longer refer to the Industrial Mathematics Group's AI policy: the [Levels](levels.md) page defines the levels, and a repository's or organisation's own guidelines may ask for more, never change a level's meaning (contract 4.1). `lint` links to the Levels page, and the pull request template that `aisignoff template` writes points to it. The docs drop the group's workflows tip and template example.
- **Changed:** when the check before the merge gets a base that is in the default branch only through a merge (a stacked pull request whose base landed), its message says that GitHub's merge preview may be out of date, and how to get a current one. The organisation's PR-signoff workflow builds the preview from the current base branch.

## 0.35.2

The contract, after a re-read of its revision (GPT Sol), and the fixes it asked for.

- **Levels:** a record file names the file its path had when it was recorded: a review of `a.txt` recorded before `a.txt` was renamed to `b.txt` follows `b.txt`, and a copy of the same bytes added under `a.txt` later gets no review (it got the review, and `b.txt` lost it).
- **Breaking (small):** a record entry without `AI-Reviewed-by` is a configuration error (exit code `2`), whatever it covers; it failed `lint` only while it covered a line. Such a file may be deleted by a pull request, as any record file that can't be read.
- **Output:** `report --tree --json` has `pull_request` with `--declare-from`, as `report --json` does. `diff --json` lists what `lint` reports about the repository among `problems`.
- **The contract:**
  - **Fixes (3):** a fix may decide only a case the baseline *expressly* leaves open (best-effort checks, known limitations). A fix that makes plain `lint` fail must correct the acceptance of an input the baseline rejects. The baseline counts over summaries.
  - **Inputs (2.1):** the inputs of a result name `HEAD`, the default branch's commit, the revisions options name, and which files git tracks. History's statements about the preview and merge versus squash refer to the exceptions of 2.6.
  - **Order of resolution (5):** the table follows the code: records are validated first, an override ends resolution, then the owner, its message, the corrections (the last that gives an axis), `ai-reviews-since`, the fallback, the reviews (with the human review's tie), the findings anchor and validation. It says which problems each step clears.
  - **Grammar (4.3):** fences and comments are defined exactly. An invalid findings value is an error even next to a valid one. A later structured grammar is marked and applies from a commit the repository names, never to messages before it.
  - **Gate format 1 (10):** it fixes keys, defaults, path globs, the order of the organisation's and the repository's rules, `inherit` and how the minimums judge. A rule a release doesn't know stops the check.
  - **Diagnostics (6.2, 6.3):** the contract says where each JSON output reports failures, and which keys are conditional or may be `null`. JSON "contains" `format`; it doesn't "start with" it.
  - **Support (1.3, 8):** a deprecation needs a further 1.x minor release after the one that announces it. Git 2.34 stays the lowest git until Ubuntu 22.04 leaves standard support and an earlier minor release has announced the new one. A patch release keeps the Python and git versions of its minor.
- **The conformance corpus:** a case pins the copy under the old name (47).

## 0.35.1

The fixes of a GPT Sol review of 0.35.0, which checked the fixes of 0.35.0 and the rest of the code base again.

- **The check before the merge:**
  - Which branch is the default one is the base branch's word: a pull request that set `default-branch` to an older branch could have its description skipped as one "into another branch". A pull request into another branch is still refused a change of protected settings.
  - Which files an override covers is compared file by file, so reordering or editing ordinary annotations that uncovers or shadows an override is a protected change too.
  - A self-check among the reviewers gives no tier: it can't make up the tier an independent reviewer lacks.
  - A record of a commit's lines in every file is judged with the rules of each file the commit changed, also one excluded or under an override, and a `[[commits]]` correction with the rules of the files its commit's lines are in now, followed through renames.
  - An annotation is checked for the names its levels need, and `annotate` judges generation and human review only, as the check does.
  - On a pull request opened by a bot, `Reviewed-by` must name the Responsible person's login as `@login` or a word of its own (`Joanne` doesn't name `@ann`). The signoff request workflow names the requester.
- **Core:**
  - A hash in `SIGNOFF.toml`, a record file, the ignore-revs file or a setting names a commit by its id, never a tag or branch that looks like one (`abcdef0`), which could move.
  - A file renamed back to a name it had keeps a review of its content.
  - A `SIGNOFF.toml` with a byte order mark keeps the place of moved records (the history of `[review] dir` read past it).
  - A pull request description file is read as bytes, as git stores a message: a lone carriage return breaks no line. A key right after a closing `-->` isn't at the start of its line.
- **Robustness:**
  - `attest` creates a record file and never replaces one, also when two runs write the same name at once.
  - A blame cache file carries a digest of its content and is checked on reading (cache format 6): a changed or foreign file is no cache.
  - A dangling symbolic link at `SIGNOFF.toml` makes `init` stop, rather than write outside the repository. A symlinked ignore-revs file is refused by `badge --commits` too.
- **Output:**
  - `pr-body --model` names the version that wrote (`Test Model 5.5` in the box of `Test Model 5`).
  - The gate keeps models of the same name and version from two vendors apart.
  - `diff --json` names an invalid findings line or a missing report among `problems`.
  - `report --files` of static mode says the declarations are self-declared.
- **Examples:** `signoff-badges.yml` checks the pull request's description like `signoff-lint.yml`, also when it is edited.
- **The conformance corpus:**
  - Every expectation (levels, reviewers, `lint`'s exit code) is checked with and without the carried-forward blame cache.
  - Three new cases: a file renamed back, a finding under a deeper anchor, and a moved review folder with a BOM in `SIGNOFF.toml`, landed both ways.
- **Docs:**
  - The contract says a repository without `SIGNOFF.toml` is checked on its description only, that `core.excludesFile` is never read, and that the cache is trusted like `.git`.
  - `--allow-protected-change` trusts a change to `[history]` for its own check.
  - The review guide and *Reviews* say a finding is cleared by a review as deep as the deepest review of its lines.
- **The contract, after a review of its design** (GPT Sol):
  - The baseline of fixes is the contract, its normative pages and the corpus as published with 1.0.0. A case added later only illustrates a guarantee, and a fix may change a level, name, finding or whether plain `lint` passes only to correct a conflict with that baseline or decide an open case, under **Levels** with the rule, the inputs affected and the results before and after.
  - Reproducibility (the record) and the preview are two promises: the preview is what will land with the same description and tree, the landed result counts, and its exceptions are named.
  - The level definitions are those published with 1.0.0; the AI policy, the examples and the tiers are guidance. A paragraph says what the record proves and what rests with the repository's controls.
  - One table gives the order of resolution. Coverage of a file review through renames, copies and restored content is defined, and the order of reviews in one commit is a deterministic tie-breaker.
  - Record files: required and optional keys, and deleting one that can't be read. Repairing a single review is reserved for an opt-in 1.x feature (D8).
  - The message grammar defines its input: a commit's body, a description read whole, line feeds only. Unmarked messages keep the 1.0 grammar.
  - Format 1 of `--json` gives units, ordering and how missing and invalid levels show. Each command says where its diagnostics are.
  - The gate's format version keeps the syntax and meaning of its rules. Its policy (rankings, name recognition, fetching the default) may evolve.
  - Deprecations come six months and one minor release ahead, with the replacement named. Exact pins are recommended, not a condition. Each release names its tested git and Python. The lowest git rises only with notice.
  - The corpus's case of a moved review folder no longer tests a byte order mark too; that has a case of its own.


## 0.35.0

The fixes of a GPT Sol review of the whole code base before 1.0.

- **Gate:**
  - A G1–G3 declaration whose `Assisted-by` names no model (`Assisted-by: ,`) passed a ranked gate: names need a letter or digit, and the gate needs a model to judge. The same holds for `Reviewed-by` and `AI-Reviewed-by`.
  - A record file whose name holds a line separator (U+2028) wasn't seen as a record by the check of the review folder, so a pull request could add it next to other changes: the check reads git's file lists NUL-delimited.
  - **Breaking (stricter):** which annotations have `precedence = "override"` is a protected setting. An override sets its files' reviews and findings aside, so a pull request adding one could hide an open finding.
  - With `--allow-protected-change`, a file that the change edits and excludes (or puts under an override) is still judged with its path's rules against the description: the change's new settings don't lower the bar for itself.
  - **Breaking (stricter):** on a pull request opened by a bot, "Key: value" lines must name the Responsible person in `Reviewed-by`. They land as written, so replacing the name before the merge gave another result after it.
- **Core:**
  - A review of a file's content follows the file through a rename also when a new file takes the old name later, from where the content was at that name. It counted for no line, with a warning.
  - A `[[commits]]` entry for a commit off the first-parent history may be deleted by a pull request (it covers no line); the check refused it when the commit had changed an excluded file.
  - **Breaking (small):** the entries of the ignore-revs file are commit hashes (7 or more hex digits, never a tag or branch, which could move), and an ignore-revs file that git ignores doesn't count. `SIGNOFF.toml` must be a regular file, not a symbolic link: a file outside the repository decided the levels.
  - git runs without `GIT_SHALLOW_FILE` and a few more variables that point it at other history.
  - A removed HTML comment leaves a space: `AI-Genera<!-- -->tion: G0` is no key line.
- **Robustness:** a damaged blame cache file is a miss, not an internal error (exit `3`). `attest` and `correct` check git's version first, as the commands that read history do.
- **Output:** `diff --json` lists what is wrong with the declaration of the change in `problems`. `badge --commits` counts a commit with an invalid findings line as unknown, as `lint` reads it.
- **`init`** writes the gate file only with `--history`: static mode has no gate. The review guide of a static repository says so, without the review folder or the gate.
- **The conformance corpus:**
  - Every case now also runs with a blame cache carried forward from commit to commit.
  - Cases can check the reviewer shown.
  - Five new cases: a symlink, text after a binary version, a file review that follows its file, reviews recorded in one commit, and the later reviewer on a tie with the owner's review.
- **The contract:**
  - A case that contradicts section 5 is a bug of the corpus, corrected under **Levels**; every other change of a case is for 2.0.
  - Reviews recorded in one commit count by the path of their record file (5.5).
  - Overrides are the second exception to "SIGNOFF.toml can't change a finding".
  - The gate's rules are inputs of the check before the merge (2.1).
  - Index flags aren't supported (they were documented as read).
- **Docs:**
  - The merge queue catches an empty description only with `undeclared = "error"`.
  - Known limitations name a review of a branch's content after a squash, and a record file that can't be read.

## 0.34.1

- **The conformance corpus:** `tests/conformance/` holds 37 small histories that pin how lines are resolved, rule by rule of contract section 5: one owner per line, the landing commit, reviews and their order, the findings anchor, units, `ai-reviews-since`, the check before the merge, template boxes, static mode, `precedence = "override"` and moving the review folder. Each is checked landed as a merge and as a squash commit where it applies, and with and without the blame cache. The contract makes them binding for 1.x (section 3): changing an expected result is a change of levels, adding a case is free. Section 3 no longer freezes undecided cases as they happen to be: a gap may be decided under **Levels**, as long as no case of the corpus changes. A fix that makes plain `lint` fail on history it accepted follows section 3 too (section 10).
- **The documentation is rebuilt around the current model.** New pages: *How a line gets its levels* (one owner per line, descriptions, corrections, without the old diagrams and walkthroughs), *Reviews* (a person's reviews, the review folder, how reviews combine with the findings anchor, starting fresh), and *The check before the merge* (what `lint --declare-from` checks, kinds of pull requests, merge queues), next to *The gate*, which now also holds the minimum levels and model tiers. *Annotations and static mode* compares the two modes. *CI and workflows* is about setup only. The overview, the quick start and the README start from history mode. The exact message grammar lives in the contract (4.3).


## 0.34.0

The fixes of four independent reviews of 0.33.1: the 1.0 promises, robustness, the core line logic and the gate.

- **Record files have a format version:** an optional `version = 1` at the top, which `attest` writes. Record files are add-only and never rewritten, so a later format must be told from this one by the file itself; a higher version is a configuration error that names the newer aisignoff.
- **Gate:**
  - An annotation that a pull request changes is judged on generation and human review only. Its AI review is A0, so a path whose rule sets `min-ai` failed every annotation change, and a repository whose gate has one couldn't add its first `SIGNOFF.toml` with `[history]` in a pull request.
  - **Breaking (stricter):** a record file a pull request adds is judged by the gate (the reviewer's ranking, effort and tier, for its path) also when it covers no line yet, such as a file under `precedence = "override"`. Unjudged, it counted once its lines resolved.
  - **Breaking (stricter):** on a pull request opened by a bot, the human review is the Responsible person's also with "Key: value" lines, whatever `Reviewed-by` says. A `Reviewed-by` that names a bot fails the check.
  - A `[[commits]]` correction is judged with the rules of every file whose lines its commit landed, not only those for `**`.
  - A change to `.github/aisignoff-gate.toml` is noted. The description and the lines are judged against the same gate commit.
- **Core:**
  - Deleting a record and adding the same bytes in the same folder records it anew. It kept the old place, which before the merge counted differently than after it.
  - A pull request that moves the review folder (`[review] dir`, with `--allow-protected-change`) previews the order the records land with, and the check allows the move: each file keeps its name and content.
  - A commit-scoped attestation with `path` follows its file through renames after the commit. A new file under the old name took its place.
- **The 1.0 promises:**
  - git runs without the personal attributes file (`core.attributesFile`) and without variables that point it at another repository, index or attribute source (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_ATTR_SOURCE`, …).
  - The blame cache is used only by the release that wrote it.
  - `report --json` lists "no files found" among `problems`, as `lint` fails on it.
- **Robustness:**
  - `lint` exits `2` when its reader stops early (`lint | head` under `set -o pipefail`); it exited `0`.
  - Messages and descriptions break lines at newlines only, as git and GitHub do. U+2028 and other separators could hide a declaration in what renders as one sentence.
  - `report --files` escapes file names, sources and errors.
  - `attest -a A2` or `A3` refuses a reviewer that names no report, rather than writing a record `lint` fails on.
  - An empty `--root`, `--html`, `--since`, `--model`, `--out`, `--to` or `--title`, a negative `--max-files`, and `badge --commits` with `--landed` or `--weight` are usage errors.
  - A UTF-8 BOM at the start of `SIGNOFF.toml` or a record file is read past.
  - `pr-body` skips a symlinked pull request template, as GitHub does.
- **Docs:**
  - The contract lists the repository's own git configuration and attributes among the inputs (2.1).
  - It says how units are owned when an ignore-revs commit changed them (5.6), that the folder move is allowed (4.4.3), and that a new value needs `requires-aisignoff` as a new key does (4.2.3).
  - It says that static mode's badge suffix is stable (6.4) and that the merge-queue ref applies to `report`, `diff` and `badge` too (8).
  - The JSON reference describes invalid values, `undeclared`, fractional counts, `errors` of all parts, `kinds` and `--depth`.
  - The commands reference documents `init`'s AI options in static mode.

## 0.33.1

The fixes of an independent review of 0.33.0.

- **Breaking: no more replacing a broken AI review.** A recorded AI review no longer replaces a landed commit's own AI review that breaks a rule (since 0.31.0). The rule wasn't in the contract, and it let a shallower review erase a deeper review's findings, against 5.3 and 5.5. A broken AI review is settled by starting the AI reviews fresh after it with `[history] ai-reviews-since`, which also clears its errors.
- **Breaking: `ai-reviews-since` and `require-trailers-since` take a commit hash** (at least 7 hex digits). A branch or tag named another commit after the merge (`ai-reviews-since = "main"` reset every review once it landed).
- **`ai-reviews-since`:** the AI review of a commit up to it that declares levels but no AI review is A0 too, as the contract says, instead of an error. A record file reset by it may be deleted also after the review folder moved: it is ordered as when it is loaded.
- **The check before the merge:** a branch commit with "Key: value" lines and ticked boxes counts with the highest of their generations.
- `diff --json` has `mode`, as contract 4.5 says. `badge --commits` counts a message with both "Key: value" lines and ticked boxes as unknown, as `lint` reads it.
- Docs: the contract carves `ai-reviews-since` out of "SIGNOFF.toml can't change a finding" (5.5, "Who writes what", Levels); a findings line next to A0 isn't read (4.3); the exit codes name `ai-reviews-since`; 6.4 covers `badge --commits`' file names; 4.4 is numbered in order. The text report, the HTML page, the review guide and comments describe the anchored findings, and F- names a reset.

## 0.33.0

Two simplifications for 1.0: reviews can be started fresh, and there is no placeholder level.

- **New: `[history] ai-reviews-since = "<commit>"`.** Every AI review recorded up to that commit of the default branch, its own included, counts for nothing: those of commit messages and pull request descriptions, and the record files the review folder had by then. Their lines are A0 and F-, and their errors go with them; reviews recorded later count as always. A review isn't a property of a line, as its generation is: when old reviews are wrong, incomplete or break a rule, start them fresh and record new ones ([Starting the AI reviews fresh](reviews.md#starting-fresh)). A record file reset this way covers no line, so a pull request may delete it. `badge --commits` counts a reset review as A0.
- **Breaking: `TODO` is gone.** A level is valid, invalid or missing. `TODO` in `SIGNOFF.toml` is an invalid level (a configuration error), and in a commit message or a pull request description an invalid level, which `lint` fails on as it failed on `TODO`. A level line left empty (`Human-Review:`) and a group of template boxes with none ticked declare nothing: the level is missing. `-g`, `-H` and `-a` no longer take `TODO`, and `-H` no longer writes `Reviewed-by = "TODO"`; a name `TODO` is an ordinary name. `pr-body`'s "Key: value" lines leave the values empty. The dev guide tells an agent in a repository without `[history]` to give the person the `annotate` command instead of writing `-H TODO`. See [Upgrading](migrating-0x.md#to-033).
## 0.32.1

The fixes of an independent review (GPT Sol) of 0.32.0 against the 1.0 contract.

- **Errors a recorded review couldn't clear:** a `[[commits]]` correction of a commit was checked with the commit's AI review, which no entry can change, so `lint` kept failing after a recorded review repaired every line; a landed entry is now judged on the axes it sets, as a new one was. A recorded review replaces an owner's AI review that breaks any rule of the AI review (such as a `TODO` among its reviewers), as `lint` validates it; it only checked for a reviewer.
- **The check before the merge:** a diff driver's algorithm (`diff.<driver>.algorithm` for a path with `diff=…`) changed which lines a pull request's preview gave its declaration; the preview's diff always uses git's default algorithm, as `git blame` does. A branch commit with conflicting `AI-Generation` lines counts with the highest. A record entry the change adds is checked for its reviewer also when it covers no line. A record file the default branch can't read may be deleted, the one way to repair it.
- **Order of reviews:** moving the review folder in a commit that also added a file of the same bytes as a record elsewhere could give that file the record's place, and a newer review's findings to an older one; records of the same file name are matched first. A file name with the byte `\x1e` could split git's change list and reorder reviews; it is read field by field.
- **Coverage:** a review of a file's content in a merged branch read the lines of another file with the same content in that commit, and counted for no line; it reads the attested file.
- Fixed: `attest --commit` and `correct` on a feature branch accepted its commits, which `lint` then refused: they check the default branch's first-parent history. A description on standard input is read as UTF-8 whatever the locale. `AI-Review-Findings: **Minor**.` is read like `**Minor.**`. A model box is read from its own line. Without git installed, history mode falls back to the annotations with a warning, as outside a work tree.
- Docs: the contract's mode definition follows the default of `enabled`; static mode's check of a pull request includes plain `lint`'s file check; a report a pull request modifies counts as its report, as the check always read it; "Who writes what" and `--at` follow the findings anchor; known limitations name index flags (`assume-unchanged`, `skip-worktree`) and landed records without findings.

## 0.32.0

The findings of a line are anchored at its deepest review, the rule for 1.0 (contract 5.5).

- **Breaking (findings can only rise):** of the AI reviews of a line that gave findings, the anchor is the last one recorded at the highest level; the line shows the worst finding of the anchor and of every review recorded after it. A review clears a finding only when it is at least as deep as the review that found it, and any later review can raise one. Up to 0.31, the newest review of any depth set the findings, so an A1 recorded after an A3 that found a critical problem showed the line as A3 with F0, next to the A3's report. Findings that a deeper review left open come back where a shallower one had cleared them; no AI or human review level changes.
- On a tie of AI review levels, the names shown are those of the review recorded last, the owner's at the place it was recorded, as for the findings; the owner's always lost the tie before.
- Docs: Findings in Levels, the review folder and "Fixing a finding" in Declaring lines (the review that clears a finding is at least as deep as the one that found it), the contract (5.3, 5.5), known limitations, and both guides.

## 0.31.2

The fixes of an independent review of the core logic of 0.31.1.

- **Errors no pull request could clear:** a landed commit's AI review that breaks a rule (an invalid findings line, conflicting `AI-Review` lines) failed `lint` for good, since `SIGNOFF.toml` can't correct an AI review. An AI review recorded in the review folder for those lines now replaces it, with its problems, as it already did for one that names no reviewer. A template that ticks two generation levels is a problem of the generation only, which a `[[commits]]` correction of `AI-Generation` settles; it was copied onto every axis.
- **Breaking:** the reading of old templates' AI review boxes by their words (0.31.1) is removed: boxes are read by their labels again, as up to 0.31.0. It was special logic for a few repositories' old commits, and it also read a reviewer's own text as the box's words ("in a new AI session, without the generating conversation" in an A2 box read it as A1). A commit whose old A2 box was ticked without a model fails `lint` again until a new AI review of its lines is recorded in the review folder, which replaces it (below). The old self-check box reads as A1 again.
- **Records:** a record file whose entry names nothing (a commit prefix that no longer resolves) failed `lint`, and the add-only folder refused deleting it. A change may now delete it: it counts for no line.
- **Static mode:** the review folder isn't read without `[history]`. A `.toml` file there that isn't a record file stopped every command with a configuration error.
- **`badge --commits`:** a commit that a `[[commits]]` entry declares, whose message gives no AI review, counts as A0, as in `report`; it counted as unknown.
- **Breaking (small):** the `path` of an attestation must be one file relative to the project root: an absolute path, `..`, `.`, an empty segment or a trailing `/` is a configuration error. Such an entry covered no line, and `attest` never wrote one.
- Fixed: an invalid level such as `a2` ranked as its digit when reviews were compared.
- Docs: a static annotation needs its `AI-Review`; `annotate` and `init` write A0 (the reference said it defaulted to A0).

## 0.31.1

- **Levels (history):** the AI review boxes of the templates of `SIGNOFF.toml` version 3 and before are read by what they say. Their A1 ("the AI that wrote the change checked its own work") is A0, today's self-check; their A2 ("a new AI session, without the generating conversation"), which has the words of today's A1, is A1, by the models that wrote the change unless the box names one. Up to 0.31.0, a commit that ticked the old A2 box without a model was an A2 that names no reviewer, which `lint` failed on, and that only a `[[commits]]` correction of its AI review could settle, which 0.31 no longer has. Commits that ticked the old self-check box drop from A1 to A0.

## 0.31.0

Two modes that don't mix: **static** declarations, where `SIGNOFF.toml`'s annotations declare everything, and **history**, where git's history declares the lines and `SIGNOFF.toml` never declares an AI review. See [Two modes](signoff-toml.md#two-modes) and [Upgrading](migrating-0x.md#to-031).

- **Breaking (history):** with `[history]`, `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` are a configuration error in every table of `SIGNOFF.toml`, also `AI-Review = "A0"`: it is a person's file, as a record file of the review folder never holds a person's review. Its AI axis is A0: an annotation's AI review is A0, a `[[commits]]` correction corrects generation and human review only (a commit it declares whose message gave no AI review is A0), and a person can neither set nor clear an AI finding there. An AI review comes only from a pull request's description or a record file of the review folder. Delete those lines, on the default branch directly.
- **Breaking (history):** `annotate`, `init` and `correct` refuse `-a`, `--ai-reviewed-by` and `--findings`; `attest` no longer takes `-g` or `--assisted-by` (`attest -H` writes a person's review into `SIGNOFF.toml`, `attest -a` an AI review into a record file). The signoff request form and workflow lose their AI review field.
- **Breaking (static):** without `[history]`, `[[commits]]` and `[[attestations]]` are a configuration error, and `attest` and `correct` are refused: they declare lines from history. The gate is off: the check of a pull request checks the description's built-in rules and the protected settings, not minimum levels or model tiers, and the review folder is no longer add-only. The same holds for a repository without `SIGNOFF.toml`.
- Static annotations declare all three levels; `annotate` and `init` write `AI-Review = "A0"` unless given `-a` (with `--ai-reviewed-by` and `--findings`).
- Static results say they are self-declared: `report` (text and Markdown) and the HTML page carry a note, `--json` output has `"mode": "static"` or `"history"`, and badge labels end in ` (self-declared)`. `lint` notes record files that count only with `[history]`.
- An AI review recorded in the review folder replaces, on the lines it covers, a commit's own AI review that names no reviewer (an A2 box of an old template ticked without a model), which `lint` fails on and which `SIGNOFF.toml` can no longer correct.
- The contract has a section on the two modes (4.5).
- This repository's `SIGNOFF.toml` drops its `AI-Review = "A0"` lines and the corrections of the old template's self-check box: those commits' own A1 counts again until newer reviews are recorded.

## 0.30.1

The fixes of two independent reviews of 0.30.0.

- **Records:** a change could delete a review record (or remove an attestation of `SIGNOFF.toml`) of content a merged branch had, although it still covered lines: the check worked out which lines that content had without the commits that wrote them, and took the record for one that covers none. It works them out as when the record is loaded.
- Fixed: an attestation of content that only a pull request's own commits had (attested before a squash merge) became a `lint` error on the default branch that no pull request and no `gc` could clear. It counts for no line, with a warning, and `gc` deletes it.
- **Pull request check:** `lint --declare-from` (and `report --declare-from`) without `--base` skipped the check of the protected settings and of the records a change removes; `--base` defaults to the default branch.
- Fixed: a `[[commits]]` correction was judged by the word checks also on the axes it doesn't set (the commit's landed AI review); `gc` deleted the records of files under `precedence = "override"`, which count again when the annotation goes; a repository's `log.showRoot = false` changed the levels of what the first commit added.
- **Breaking (small):** the `commit` of a `[[commits]]` entry needs at least 7 hex digits, as for attestations: a shorter one becomes ambiguous as the history grows.
- Docs and examples: the `[[commits]]` step of "To 0.30" works as written; the example lint workflow checks the pull request's description, also when it is edited; an empty findings line is `null` in `report --json`; the snippets pass `GH_TOKEN`; smaller fixes of messages and the signoff request example.

## 0.30.0

No more legacy: what earlier releases kept reading for old repositories is gone, with a clear error and a step in [Upgrading](migrating-0x.md) for each.

- **Breaking:** AI reviews (`AI-Review`, `AI-Reviewed-by`, `AI-Review-Findings`) in a `[[attestations]]` entry of `SIGNOFF.toml` are a configuration error: AI reviews are recorded only in record files of the review folder (since 0.27.0); those from before were read, and counted before every record file. `SIGNOFF.toml` attestations record a person's review only.
- **Breaking:** a `[[commits]]` entry may set the AI review to A0 only; A1–A3 or `AI-Review-Findings` there are a configuration error. Record the review with `attest --commit` instead.
- **Breaking:** keys of earlier releases are refused, named as removed: `[policy]` and `merge-method` (0.29), `[review] recheck` (0.30). An older `version` (1–3) has one message; the special ones for `AIDECL.toml` and `SIGNOFF.snapshot.json` are gone.
- **Breaking:** `--allow-policy-change` is now `--allow-protected-change` (it lets a pull request alter `exclude`, `[history]`, `[review] dir` or the blame ignore file); `attest --signoff`, which did nothing since 0.27, is removed.
- **Breaking:** a `[[commits]]` entry for a commit inside a pull request (not on the default branch's first-parent history) is an error instead of a warning, as such a commit declares nothing; `correct` refuses one. An `[[attestations]]` entry with `AI-Generation` or `Assisted-by` is a configuration error instead of being ignored.
- Docs: Upgrading covers 0.29 and 0.30 (older releases link the docs of 0.29.2); the contract has no history notes left; the example signoff request workflow no longer reads the fields the form doesn't have.

## 0.29.2

The fixes of an independent review of 0.29.1.

- **Levels:** a review folder moved while `SIGNOFF.toml` still had a table that 0.29 refuses (`[policy]`, `merge-method = "rebase"`) lost the order of its reviews: the moved record files counted as recorded by the move, so an older review could clear a newer critical finding. Where the review folder was is read from `[review] dir` alone.
- Fixed: before the merge, the AI review of the pull request's description counted before the reviews that have landed, after the merge after them; it counts after them before the merge too, as the contract says.
- Fixed: the check before the merge went on when the default branch's `SIGNOFF.toml` can't be read with this version (a `[policy]` that wasn't removed there first), and took its entries for the change's. It stops with exit code `2`, as [Upgrading](migrating-0x.md) says.
- Fixed: in a SHA-256 repository, the one pass over the history found only the symlinks among the binary and empty files and symlinks; the others took two git calls each again.
- Docs: the help of `lint --strict` and `--landed`, and [Known limitations](limitations.md) on the AI reviews that `SIGNOFF.toml` has from before 0.27.0, which count before the review a line's owner declares.

## 0.29.1

Faster without the cache, and a smaller cache, after measuring what the cache saves.

- The commits that last changed the binary and empty files and the symlinks are found in one pass over the history instead of two git calls per file, and are no longer cached (the part of the cache behind the fixes of 0.19 and 0.28.7). Without a warm cache, a repository with many binary files is twice as fast; with one, a run takes 0.1–0.4 s longer. Cache format 5.
- Fewer git calls for the reviews: where each checked content was comes from one `git log` of the attested files, and commits and the hashes of the files are asked once per run. `lint` of a repository with many reviews (this one) takes about 1.2 s instead of 3 s.
- The example workflows keep the blame cache from run to run: each run restores it, and only the runs of the default branch save it, so no pull request can change what a later run reads. `docs/ci.md` and [The blame cache](cache.md) show the same steps, with new measurements.

## 0.29.0

The core features only: features with few users that needed constant fixes are gone, so that what stays is robust. See [Upgrading](migrating-0x.md) for what to change.

- **Breaking:** `[policy]` in `SIGNOFF.toml` (deprecated since 0.28) is removed: it is a configuration error that points to the gate's `[[review]]` `min-human` and `min-ai`. `--allow-policy-change` keeps its name and lets a pull request alter the protected settings (`exclude`, `[history]`, `[review] dir`) and the blame ignore file.
- **Breaking:** `merge-method = "rebase"` is no longer supported (a configuration error): the merge or squash commit that lands a pull request declares its lines. Merge and squash commits were always read alike, so `merge-method = "merge"` or `"squash"` decides nothing; it is accepted with a note asking to remove it.
- **Breaking, levels:** AI reviews of a line count only in the order they were recorded; "the review of newer content wins" is gone. A review of older content recorded later (`attest --at`) counts after an earlier one, on the lines its content had: a line changed since keeps the other review.
- **Breaking:** release-branch mode is removed: `--landed` always takes `HEAD`'s first-parent history as the default branch's. On a release branch, a merge that syncs the default branch owns what it brings in.
- `gc` counts only the commit that owns a line: a `[[commits]]` entry for a commit inside a merged pull request covers no line, as such a commit declares nothing.
- The notes about what merges brought in are gone (a `git pull` merge with commits inside that declare levels, a pull request merged into another that declared a higher generation); a revert is noted by the reverting commit's own message. The levels are the same; one git call less per merge that owns lines, and the cache no longer stores what merges brought in (cache format 4).
- `badge --commits` reads the values of the policies before (`AI-Review: A-`, `AI-Verification: V0`–`V3`) as `lint` does: they are no levels, so that axis is unknown.

## 0.28.9

A simplification of the core, without new behaviour: code that no longer had a use is gone, and each rule that two or three parts of aisignoff applied in their own way (and that had started to drift apart) is written once. The code is about as long as before, since the shared parts are documented where they are.

- One rule decides whether a record covers no line, for `gc`, for a record file a change deletes and for an entry of `SIGNOFF.toml` a change removes; one lookup finds the default branch, for `lint` and `badge --commits` (which now also follows origin's default branch and GitHub's event, as `lint` does); one reader for git's lists of changes; one check of a new declaration (the hard rules, then the gate), for the description, a correction and each line; one reading of the "AI-Review-Findings:" line before the merge and in history.
- `badge --commits` no longer counts an AI review that names no reviewer separately in its summary: like every other value that breaks a hard rule, it is counted as unknown on its axis.
- Removed: code for git older than 2.34 (which aisignoff refuses), the special case for the merge preview in the check of the branch's generations (its message declares nothing), and fields and helpers that nothing used.

## 0.28.8

The fixes of the review of 0.28.7 against the draft 1.0 contract by GPT Sol 6.2 ([reviews/2026-12-03-v0.28.7-contract-sol.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-03-v0.28.7-contract-sol.md)).

- **Levels:** moving the review folder kept the place of only one of two record files with the same content (0.28.7): the other one counted as recorded by the move, so an older review could become the newest one and clear a critical finding. Each moved record file keeps its own place, the one of the same file name first.
- **Levels:** a whole-file review of content found on a merged branch covered every line written before that content, also a line the branch had dropped and the merge kept, so a clean review cleared that line's finding. It covers the lines that content has.
- **Pull request check:** a merge of the change's own at the tip of its branch, with the default branch as its first parent, was taken for the CI run's merge preview and skipped, so a G0 description passed for a G3 merge. Only a merge checked with `--base HEAD^1`, or GitHub's merge preview, is skipped.
- **Levels:** an AI review box with a word that starts with "Model" (`Models supported: example`) took the text after it for the reviewer. Only the word `Model` on its own names one; the contract and the exact form say so.
- Fixed: with the blame cache, a repository in a folder whose name isn't ASCII (`café/`) failed under the C locale (exit code `3`): git's output is read as UTF-8, not in the locale's encoding, also for the project prefix and the repository's top.
- Added: `report --json` and `report --tree --json` have `problems`, what `lint` reports about the repository rather than a file (a record that names a commit that doesn't exist), so that a consumer of the JSON sees what makes `lint` fail.
- Fixed: `badge --commits` accepted a `require-trailers-since` that names a commit outside the default branch, which `lint` refuses (exit code `2`).
- Docs: the exact form said that a landed commit by a bot without "Responsible person" is an error, the contract that its author is taken as written, which `lint` does. The exact form says so too. The contract says how a moved record file keeps its place.

## 0.28.7

The fixes of the review of the whole codebase at 0.28.6 by GPT Sol 6.2 ([reviews/2026-12-03-v0.28.6-sol.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-03-v0.28.6-sol.md)).

- **Pull request check:** a merge inside the branch (a pull request merged into this one) that said a higher `AI-Generation` than the description was skipped, so a G0 description passed for G3 lines. Only the merge preview of the CI run is skipped.
- **Gate:** a record file under the name of one that `gc` had deleted counted as landed, so the new review skipped the gate's checks (an A2 by a tier-1 reviewer passed). A record file has landed only if the default branch has it.
- **Levels:** a record file's place in the order of the reviews came from the first commit that added its content anywhere, so a draft committed outside the review folder could move a review that lands later before an earlier one, and its findings were lost (F3 back to F0). A record file keeps an earlier place only when it was moved in one commit from the review folder of that time.
- **Levels:** a binary or empty file or symlink renamed into a project below the top of the repository from outside it was given to the renaming commit when that project was reported, and the shared cache passed that on to the report of the whole repository. Renames are followed with names from the top of the repository; the cache format changes, so cached owners are worked out again.
- Fixed: a review of the file that took a path another file was renamed away from counted for no line after the next edit of the file. It counts when its content was at that path after the rename.
- **Records:** the pull request check let a change remove the correction of a commit whose lines are in excluded files, which `gc` keeps (they come back when the exclusion is lifted). It decides as `gc` does.
- Fixed: `attest -a` judged the reviewer by the gate's rule for `**`, not the rule of the attested files, and refused a review that the pull request check accepts. It checks the files given, or those the commit changed.
- **Example workflows:** the signoff request workflow started a dispatched workflow without the `pull-request` input (`signoff-badges.yml`) when it refused the input, and that check passed before the requester signed off. It no longer starts such a workflow, and reports an error.
- **Example workflows:** they read the organisation's default gate without a token, so a busy runner could hit GitHub's rate limit, and `lint` stopped with exit code `2`. They pass the job's token as `GH_TOKEN`.

## 0.28.6

The fixes of the release-readiness review of 0.28.5 by GPT Astra 6.2 ([reviews/2026-12-02-v0.28.5-contract.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-02-v0.28.5-contract.md)).

- **Levels:** two project folders whose names differ only by leading spaces (`pkg` and ` pkg`) shared a cache key, since git's project prefix was stripped of its spaces: one project's report could show the other's levels. Only git's line end is removed.
- **Levels:** an exact rename of a binary or empty file or a symlink in a project below the top of the repository (a subfolder with its own `SIGNOFF.toml`) gave it to the renaming commit, which the history rules keep from it: git's names were compared with the project's.
- Fixed: git still read the personal ignore file (`~/.config/git/ignore`) without a global configuration, so the files to check, and `lint`'s exit code, depended on the machine. It is turned off like the rest of the user's configuration.
- **Levels:** a ticked AI review box of a landed message without "Model:" (`- [x] **A2** Model review completed`) took the box's own words for the reviewer, so an A2 passed without one. Only the text after "Model…:" names the reviewer. A numbered list item below a box (`1. …`) was joined to its text, and so to the reviewer's name; it starts something of its own.
- Fixed: `badge --commits` counted a commit whose names were left TODO (`Assisted-by: TODO`) with its levels, and left a commit with an invalid generation (`g3`) out of every badge. A name left TODO makes its axis unknown, and an invalid generation is unknown while the other axes count.
- Fixed: a file that is there but can't be read (no read permission) counted as zero lines, and `report` exited 0 with wrong totals. It is an error, exit code `2`. A tracked file that was deleted still counts as zero lines.
- Fixed: a review folder spelt with `.` or doubled slashes (`dir = "docs/./reviews"`) didn't match its files, so a report there needed a declaration. The setting is normalised once.
- Fixed: `badge --commits` didn't check the `[history]` settings that name something (`default-branch`, `ignore-revs-file`, `require-trailers-since`), and counted on a configuration that is wrong; like the other commands, it exits with `2`.
- Fixed: `attest --commit` wrote a record of a commit inside a merged branch, which the next `lint` refused. It refuses such a commit before writing: name the merge or squash commit.
- Fixed: `pr-body --model` with two models without a box of their own put only the first into the box Other. The box lists both, separated by commas.

## 0.28.5

The fixes of an independent review of the whole codebase at 0.28.4 (by Claude Opus 5.5, high effort; a review by GPT Sol 6.2 was stopped by OpenAI's content filter).

- **Gate:** `aisignoff init` wrote catch-all rules for `**` into the repository's gate file also with `inherit = true`. The repository's rules come after the organisation's and the last match counts, so they replaced every rule of the organisation's default (its minimum levels and path rules) in every repository that ran `init`. `init` writes them only when the organisation has no default, and else as comments. **Check the gate files written by `init` 0.28.0–0.28.4**: delete their `[[develop]]` and `[[review]]` rules for `**` where the organisation's default should apply.
- **Records:** a pull request could append a copy of an older `[[commits]]` or `[[attestations]]` entry of `SIGNOFF.toml`, or reorder entries, and the copy counted as landed: the gate, the refusal of AI reviews in `SIGNOFF.toml` and the add-only check were skipped, though the copy, as the last entry, decided the levels. The base branch's entries are matched in their order: a copied or moved entry is new, and moving one counts as removing it.
- Fixed: an attestation of a path that was renamed away and taken again (a shim left at the old name, or a file renamed back and edited) was a `lint` error that no pull request could clear, since records are add-only and the entry wasn't "covering no line". It counts for no line, with a warning, and `gc` may delete it.
- **Gate:** an `Assisted-by` value that lists several models (`A (X) [effort=high], B (Y)`, as an Other box with two models reads) was judged by its first model only: the second escaped `[[develop]] min-tier` and could review the change as "a different model". Every model of the value is a writer. A writer the ranking doesn't know (`claude-opus-6`) is compared with the reviewer by its words.
- Fixed: moving the review folder (`[review] dir`) dated every record file to the commit that moved it, so the order of the reviews became the order of the file names, and an earlier review's findings could replace a later one's. A record file keeps the place of the commit that first added its content.

## 0.28.4

The fixes of two independent reviews of 0.28.3 (by Claude Opus 5.5, high effort: one of the core logic, one of the commands and the pull request check).

- **Gate:** a pull request that deleted or reordered annotations handed files to a weaker annotation, and passed: only the annotations it added or edited were checked. Every file that `SIGNOFF.toml` declares differently than on the base branch is checked now, with the annotation that declares it.
- **Records are add-only:** a pull request could remove a `[[commits]]` or `[[attestations]]` entry of `SIGNOFF.toml` that still covered lines, and lower or raise their levels (a correction gone put a commit's message back). It can only remove entries that cover no line, as `aisignoff gc` does.
- **Levels:** a whole-file attestation moved to another file that was later renamed into the attested path (`main.py` renamed away, `main_new.py` renamed to `main.py`). An attestation of a path that was renamed away and is taken again is reported, unless it checked the current content.
- Fixed: a record file that a review added in the commit that also deleted a similar one (`gc` and `attest` in one review) was read as a rename by git, so it never counted as landed: `lint` of the default branch failed and its review sorted as the newest.
- Security: the blame ignore file was read through a symbolic link, and every line that isn't a commit was repeated in the output, so a pull request could show the lines of any file outside the project in the output. A linked file is a configuration error, `ignore-revs-file` must be a relative path inside the project, and a line that doesn't look like a revision is shown by its number only.
- Fixed: a `[[commits]]` correction (and `aisignoff correct`) was checked by the gate as a whole new declaration, so correcting the human review of a commit whose writer is no longer in the ranking was refused. The gate judges only the axes a correction sets.
- Fixed: `lint --declare-from --base main` on a branch whose base is in the default branch only through a merge it doesn't have (a stacked branch after its parent was merged with a merge commit) dropped the description and passed. It fails and asks for the merge preview.
- Fixed: `annotate`, `attest -H`, `correct`, `gc`, `init` and `guide --agents-md` rewrote a file with CRLF line ends as LF, also when the message said the file was left unchanged. They keep the file's line ends, and restore it byte for byte.
- Docs: the example Pages workflow said a private repository's Pages site is visible only to people with access; it is public unless GitHub Enterprise Cloud restricts it.

## 0.28.3

The fixes of the independent review of the whole codebase at 0.28.2 ([reviews/2026-12-01-v0.28.2-astra.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-01-v0.28.2-astra.md)).

- Fixed: `guide --agents-md` and `init` still took a begin marker shown in a fenced code example of `AGENTS.md` for the section's, and deleted the project's text up to the real end marker. Markers count outside fenced code blocks only, and the begin marker closest before the end marker counts.
- **Levels:** a binary or empty file or a symlink whose name looks like a pattern (`sample[1]`) took the owner of another file it matched (`sample1`): git reads every file name as a name now, never as a pattern.
- Fixed: the gate checked an annotation that a pull request adds by the spelling of its pattern, so `docs/**` passed a rule for `docs/a` that `docs/a` failed. It checks the files the annotation covers.
- Fixed: a rule for the files of the root (`path = "*"`) applied to the pull request's description as a whole; only the rules for `**` do.
- Fixed: a network error of `gh` whose text contained "404" (a host name) was taken for a missing organisation default, so the gate went on without it. Only GitHub's own "Not Found" answer is a missing file.
- Fixed: without `SIGNOFF.toml`, `lint --declare-from --base` accepted a base that isn't a commit and didn't apply the gate's path rules to the files of the change.
- Fixed: `pr-body --model` ticked the first matching box, not the most specific one (`Writer 6` for `Writer 6.2.1` where the template has `Writer 6.2`).
- Fixed: `diff --declare-from` without `[history]` gave the description's levels to the added lines of a file under `precedence = "override"`, which keeps its annotation's.
- Fixed: `badge --commits` counted a level whose names the hard rules need but the commit doesn't give (H3 without `Reviewed-by`) as declared; it counts as unknown, as `lint` reads it. The commits of the policies before (`AI-Review: A-`, V0–V3) are counted as before.
- Fixed: a review that a pull request adds was checked by the gate only when it gave the line's highest AI level, so a weaker new review next to a stronger old one passed and still set the findings. Every new review of a line is checked on its own.
- Security: `pr-body` showed a remote URL in a message with its user and password or token; it leaves them out.
- Fixed: a level of a gate rule that isn't a string (`min-human = ["H1"]`) ended with an internal error; it is a configuration error. In the HTML report, a file named `constructor` (or another property of JavaScript's objects) lost its source view.
- **Removed:** the example of the `@signoff` assistant (`examples/workflows/signoff-assistant.yml`) and its tests, which needed the Claude SDK. Its maintained version is in [industrial-math/agent](https://github.com/industrial-math/agent) (`scripts/signoff/`). The example signoff request workflow no longer has a `workflow_call` trigger for it.
- Docs: the reviewer's guide takes "capable" from the gate's ranking instead of a fixed table. Pages that still said `lint --strict` fails on reverts and similar notes, that `lint` applies the policy, or that version 3 is read, say what the code does. The signoff request form offers only A0 for the AI review, as its workflow accepts.

## 0.28.2

The effort, without editing a template by hand.

- Added: `default-effort` for a model of the gate's ranking: what a name without an effort counts as (else the model's smallest tier). The template's comment and the guides say it.
- Added: `aisignoff pr-body --model NAME [--effort EFFORT]` ticks the box of a model and fills in its effort, from `--effort`, `AISIGNOFF_EFFORT` or `CLAUDE_EFFORT` (which Claude Code sets for the commands it runs); a model without a box goes into the box Other, or the `Assisted-by` line of the fallback.
- Docs: the guides tell agents where their effort is (`CLAUDE_EFFORT` in Claude Code, `model_reasoning_effort` in Codex's `config.toml`, `AISIGNOFF_EFFORT` for any tool) and to open the pull request with `pr-body --model`.

## 0.28.1

The fixes of the independent review of 0.28.0 ([reviews/2026-12-01-v0.28.0-sol.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-01-v0.28.0-sol.md)).

- Fixed: a review pull request failed the gate on the history of the lines it records a review for: the names of their writers (as the ranking didn't know them, or as written before it existed) and their human review were judged by today's rules. The gate judges only the review there; a writer the ranking knows still sets the tier the reviewer needs.
- Fixed: an A2 or A3 by the model that wrote the content together with a weaker other model passed, since the tier and the "another model" were checked of different reviewers. One reviewer has to be both.
- Fixed: the gate read the rules of the branch where the change forked from it, so a rule tightened since didn't apply. It reads the branch as it is now (`--base`, or the default branch's tip).
- Fixed: in a repository without `[history]`, and for files under `precedence = "override"`, the path rules didn't apply: each such file is checked with its path's rules against the description. An annotation or a `[[commits]]` entry that a pull request adds is checked against the gate too, and `annotate`, `attest` and `correct` check what they write (with a note when the organisation's default can't be read).
- Added: `inherit = "required"` in `.github/aisignoff-gate.toml`: the organisation's default must be readable, so that a 404 for a token that may not read it stops the check instead of dropping the rules.
- Fixed: a `path` of a gate rule that isn't a string or a list ended with an internal error; it is a configuration error. `init` created `SIGNOFF.toml` and then stopped when `.github` wasn't a folder; it checks that first.
- Docs: the guides name models with version and effort in their examples. The known limitations say that a landed commit whose old template's A2 box is ticked without a model fails `lint` since 0.28.0, and how to settle it.

## 0.28.0

The gate: the check before the merge gets rules of its own, which a repository and its organisation can change at any time without touching the check of history. See [The gate](gate.md) and [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-028-the-gate).

- Added: the gate's rules, in `.github/aisignoff-gate.toml` (the default branch's) on top of the organisation's default `aisignoff/gate.toml` in its `.github` repository. A **ranking** gives each model environment (name, vendor, version, effort) one tier: the digits of a version that are given are fixed, the others open, and the most specific entry counts; efforts not listed may not be used. **Rules by path**, the last match counting: `[[develop]]` sets the tier the models of `Assisted-by` need, `[[review]]` the tier a reviewer needs (`min-tier`, and `tier-diff` over the writer's highest tier) and minimum levels (`min-human`, `min-ai`). Both files together need a rule for `**` of each kind; without any `[[model]]`, only the minimum levels are checked. Checked before the merge only: the description, the lines a change adds, the record files a review adds.
- Added: `[[review]]` takes `min-tier` and `tier-diff` by review level (`{ A1 = 0, A2 = 2, A3 = 2 }`), and "a capable model" of A2 and A3 is what these rules require: the rules `init` writes require tier 2 for A2 and A3. No tiers are built into aisignoff; the levels page no longer defines capable by fixed tiers.
- Added: models are named with their tuning in square brackets, `Claude Opus 6 (Anthropic) [effort=high]`, also in a template's model boxes. Without an effort, the model's smallest tier counts. With a ranking, A2 and A3 compare models by the ranking instead of by the words of their names.
- Added: `aisignoff template` writes the pull request template with one model box per model of the ranking. `init` writes `.github/aisignoff-gate.toml` with the rules for `**`. The agents' guides list the gate's models, tiers and rules.
- **Deprecated:** `[policy]` in `SIGNOFF.toml`: minimum levels belong to the gate's `[[review]]` rules. A `[policy]` is still read, and checked before the merge only.
- **Changed:** `lint` of what has landed no longer applies minimum levels (a `[policy]`): only the gate does, so tightening them can't break the check of history. A `[[commits]]` entry that a change adds is checked against them before the merge.
- **Removed:** `SIGNOFF.toml` `version = 3` (deprecated in 0.27.0) is no longer read: a configuration error that says to convert it with aisignoff 0.27.0 and its `examples/convert-to-version-4.py`. That script and the other ones for old migrations (`inline-tags-to-toml.py`, `unfreeze.py`, `freeze-from-0.11.py`) are removed from `examples/`; [Upgrading](migrating-0x.md) links their versions of 0.27.0. So is the reading of the old pull request template, whose ticked A1 box ("its own work") was read as A0 in a landed commit: it reads as today's A1 (**Levels**, only for such commits).
- **Changed:** `lint` no longer judges the words of history: undeclared commits that look like pull requests, reverts, `git pull` merges, a merge that declares less than one inside it, and a misspelt findings line are notes, which `lint --strict` doesn't fail on. A record file's report is checked when the record is added (the gate), no longer after it has landed, so moving or deleting a report later doesn't fail `lint`.
- Docs: the record and the gate are the two layers of aisignoff ([The gate](gate.md)); the contract freezes the record, and covers the gate only as far as its commands and file format go.

## 0.27.0

Restrictions before 1.0, from the design review of 0.26.1 ([reports/2026-12-01-known-limitations.md](https://github.com/industrial-math/aisignoff/blob/main/reports/2026-12-01-known-limitations.md)): rules that kept producing edge cases are made smaller, and what they can't do is documented. See [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-027-only-the-landing-commit-declares-ai-reviews-only-in-the-review-folder). It also has the fixes of the independent review of the whole codebase that followed ([reviews/2026-12-01-v0.27.0-astra.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-01-v0.27.0-astra.md)), which were made before it was published; the findings that the [Known limitations](limitations.md) describe are documented there instead. This is the version for the trial before 1.0.

- **Levels:** only the commit that lands a pull request (its merge or squash commit) declares its lines. A commit inside a merge no longer raises the generation of the lines it wrote, and a `[[commits]]` entry for such a commit counts for nothing, with a warning. Merge and squash now give the same levels. Before the merge, a branch commit that says a higher `AI-Generation` than the description is an error of the pull request.
- **Levels:** AI reviews go only into record files of the review folder. A pull request that adds an AI review to `SIGNOFF.toml` (an `[[attestations]]` entry, or a `[[commits]]` entry with A1–A3) fails the check before the merge, and `attest --signoff -a`, `attest -H … -a …` and `correct -a A1`–`A3` are refused (`correct -a A0` takes a wrong review off). AI reviews that `SIGNOFF.toml` has already count before every record file, in their order in the file. Their order no longer comes from `git blame` of `SIGNOFF.toml`, so reformatting it can't change which review counts.
- **Levels:** `lint` checks declarations that have landed by the hard rules only: levels, required names, the policy. That a self-check isn't an AI review, that A2 and A3 name a model that didn't write the change, and that a bot can't be the responsible person judge words; they are checked before the merge (the description, the lines of a change, the commands that write a declaration), never again in history. A release that recognises more names never fails history. `badge --commits` counts the same way: an AI review that names no reviewer is unknown, the rest as declared.
- **Changed:** git runs without the user's and the system's configuration (`GIT_CONFIG_GLOBAL`, `GIT_CONFIG_NOSYSTEM`, and none from the environment); the user's `safe.directory` is passed on.
- **Deprecated:** `SIGNOFF.toml` `version = 3`, its AI review scale and its pull request template. `lint` notes it.
- Changed: the signoff request and `@signoff` assistant examples no longer record AI reviews.
- Added: two guards in the tests. The check before the merge shows the levels that land, for merge and squash, over the cases of the earlier reviews; and aisignoff's own history gives the same result with and without the blame cache.
- Docs: a [Known limitations](limitations.md) page. The contract no longer freezes the model-name algorithm; it lists the features that aren't covered by the 1.0 promise (release branches, `merge-method = "rebase"`, the V0–V3 counts of `badge --commits`) and the deprecated version 3.
- Fixed: `guide --agents-md` and `init` took a mention of the aisignoff marker in `AGENTS.md` or `CLAUDE.md` (inline, or in a code example) for the start of the section, and a second refresh deleted the project's text between it and the section's end. The markers count only on lines of their own.
- **Levels:** a review pull request could record an A2 or A3 review by a model that wrote the lines it covers, which a pull request description can't: the lines whose AI review a record file of the change gives are checked as at the gate, against the model that wrote them.
- Fixed: `report --html --with-source` read a file below a symbolically linked folder, which may be outside the project. Such a file is no file of the repository, and its text isn't embedded.
- **Levels:** a local branch named `main` or `master` was taken for the default branch when `origin` named the other one, so a feature branch with that name counted as landed and passed the check before the merge. The branch `origin` (or GitHub's event) names is the default branch; without one, the first of `main` and `master` that exists.
- Fixed: a personal excludes file (`core.excludesFile` of the user's configuration) hid files from `lint`. Files are listed with the repository's own ignore rules only, as the history is read.
- Fixed: `annotate` on a symbolic link that points to the project root wrote `**`, declaring every file. A symbolic link in the project is a file of its own.
- Fixed: the lines of a change that no description declares yet failed plain `lint` when no annotation matched them and no commit of the change declared anything; they fail nothing on their own (contract 5.7), as when a commit did.
- Fixed: the file-level `Findings` of `report --json` with `[history]` came from the errors of the file's other parts, so a file whose largest part was F3 could show F-. It is the largest part's, as its other file-level keys.
- Fixed: `correct` couldn't settle conflicting trailers of one axis (two `Human-Review` lines): the conflict was a problem of every axis. It belongs to its own axis now, and a correction of that axis settles it.
- Fixed: a commit of a pull request's branch that only deleted lines, with a higher `AI-Generation` than the description, passed the check before the merge. The check is of the change's commits, not of the lines they left.
- **Levels:** a commit that changed only the mode (the executable bit) of a binary or empty file or a symlink took it over. Its owner is the commit that last changed its content.
- Fixed: a record file whose name git quotes (a `"` in it) counted as not landed after the merge, so `lint` failed it.
- Fixed: the folder report's line view said "unchanged" for a file from which lines were only removed.
- Fixed: the example lint workflow, started by the signoff request workflow, passed before the requester signed off: the request workflow passes the pull request's number, and the lint workflow checks its description. The signoff request form and the `@signoff` assistant refuse an AI review of A1–A3 for every kind of request.
- Docs: the contract, "One owner per line", the quick start, the findings, `badge --commits`, `attest --help` and a lint warning no longer describe the rules before 0.27 (a raise inside a merge, AI reviews in `SIGNOFF.toml`, the word checks in history). The known limitations add the review of restored content and two limits of `version = 3`. The guard of the tests compares errors too.

## 0.26.1

The fixes of the independent review of 0.26.0 ([reviews/2026-12-01-v0.26.0-sol.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-12-01-v0.26.0-sol.md)): two regressions of 0.26.0 and the gaps of its fixes.

- **Levels:** an attestation written as an inline array in `SIGNOFF.toml` (`attestations = [{ … }]`), which has landed but can't be told apart by line, counted after the reviews recorded later on the same content (since 0.26.0), so a later critical finding showed as F0. It counts in the order of recording again, before the record files.
- **Levels:** a binary or empty file or a symlink renamed without a change onto a name that another file had inside the merge that landed it took that file's generation (since 0.26.0). The unit is found inside the merge by its content now, and a commit inside the merge that only renamed it leaves it to the commit that wrote it, which also raised nothing before.
- **Levels:** a tool written in front of the model (`Cursor (Claude Opus)`, `Cursor (GPT Sol)`) made different models the same (since 0.26.0): the model in brackets counts, the tool is a filler word like a vendor. An A2 or A3 whose reviewers are only models that wrote the change, and lines that name no model, is an error, as when all of them are the writing model.
- Fixed: a landed bot commit without a `Responsible person` made all three axes undeclared in reports and badges; only its human review is.
- Fixed: `correct` checked the corrected declaration without the commit's earlier `[[commits]]` entries, so it refused a second correction for what the first one had fixed (and let an invalid one through); and it ended with an internal error on a commit message that isn't UTF-8.
- Fixed: `attest --to` wrote a record file that git ignores, which is never read; it is refused. A dangling symbolic link that git ignores in the review folder no longer stops every command. The record files of a project in a folder whose name starts with a space were not read.
- Fixed: `badge --commits` counted the commits at hand in a shallow clone; it stops with exit code `2` there. The docs say which commands a shallow clone stops: those that work out lines, and `badge --commits`.
- Fixed: a badge or report written to a named pipe replaced the pipe with a file; it is written into it.
- Fixed: a message that couldn't be written to stderr gave exit code `120`; it is `2`. `report --html` takes file names in another encoding, shown with the replacement character.
- Docs: the JSON reference says how a pull request's findings value is shown, and the command reference what `badge --commits` counts as unknown.

## 0.26.0

The fixes of the 1.0 readiness review of 0.25.2 ([reviews/2026-11-30-v0.25.2-1.0-opus.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-30-v0.25.2-1.0-opus.md)). The sections follow the [1.0 contract](contract.md): **Levels** lists the fixes that change the levels or findings of existing lines.

- **Levels:** the review a line's owner declares counted as older than every attestation when the findings level was worked out. It is now ordered like an attestation: by how new the content it saw was, and when it was recorded, by the owner or, for an `AI-Review` of a `[[commits]]` entry, by the commit that added the entry. Findings change where an owner's review, or such an entry, came after an attestation of the same lines: a revert to content reviewed earlier, or an entry that restates a review, no longer hides the newer finding (an open critical one showed as F0).
- **Levels:** a binary or empty file or a symlink that a merge commit landed took the merge's generation, while the commit inside the merge that wrote it raised it before the merge (as for the lines of a text file). It is raised after the merge too now, so the check before the merge and the history agree.
- **Levels:** the human review of the ticked boxes in a landed commit whose author is a bot (a pull request that a bot opened, squashed) was by the bot. It is by the `Responsible person: @login` the message names, as before the merge; without one, that review is an error. A landed commit like that is settled with a `[[commits]]` entry that gives `Human-Review` and `Reviewed-by`.
- **Levels:** model names are compared without the provider in brackets, as the docs say: `Claude Opus 5.5 (Amazon Bedrock)`, `(Google Vertex AI)`, `(OpenRouter)` or `via AWS Bedrock` name the model of `Claude Opus 5.5 (Anthropic)`, so an A2 or A3 by them is an error (a new session of the same model, A1). An A2 or A3 whose `AI-Reviewed-by` names no model at all (`Anthropic, reviews/x.md`) is an error too.
- **Levels:** self-checks are recognised with any hyphen (`same-session`, `self‑check`), and "unlike the generating session" isn't one.
- Fixed: "Key: value" lines next to a pull request template of which no level box is ticked were "both trailers and ticked checkboxes". They declare on their own; only ticked boxes next to key lines are an error.
- Fixed: the model boxes counted from the first generation box, not the last; a key line or the findings line right below a box was joined to its text (the findings line became part of the reviewer's name), and a wrapped line below a model box dropped the model.
- Fixed: `annotate`, `attest`, `correct` and `init` emptied `SIGNOFF.toml` (or left an empty record file) when a name or a file name wasn't UTF-8, and ended with an internal error. They refuse such text with exit code `2` and write files all or nothing.
- Fixed: a record file of the review folder, or the folder itself, could be a symbolic link, through which a change outside the add-only folder rewrote a review. That is a configuration error now (exit code `2`). A record file that git ignores, a file of one machine only, is no longer read. `[review] dir = "."` (the project root) is refused.
- Fixed: a commit message, an author or a file name that isn't UTF-8 made `report --json` and `lint` end with an internal error, or write JSON that wasn't UTF-8, depending on the locale. The output is UTF-8 whatever the locale, with such bytes written as escapes.
- Fixed: more of the machine's git configuration could change the levels or stop a run: `diff.renameLimit` and `i18n.logOutputEncoding` are pinned, a `blame.ignoreRevsFile` of the user's configuration that names no file no longer stops every history command, and grafts are ignored like replace refs.
- **Breaking:** with `[history]`, a shallow clone stops every command with exit code `2`. `lint` failed with `1`, the code of a failed check, and `report` and `badge` used the file-level declarations, so a badge job without `fetch-depth: 0` published the wrong levels.
- Fixed: `badge --commits` counted an A2 or A3 that names no reviewing model, and levels in lower case (`g3`), which `lint` rejects; they count as unknown.
- Fixed: exit codes. Output that can't be written exits with `2` (it gave `120`, or `0` from `guide`), a closed standard output no longer ends in an internal error, Ctrl-C exits with `130` without a traceback, `pr-body` with a template that isn't UTF-8 exits with `2`, and a `SIGNOFF.toml` that is a dangling symbolic link is a configuration error.
- Fixed: `correct` wrote entries that `lint` then rejected (`correct HEAD -g G1` without `Assisted-by`); it checks the corrected declaration first. `attest -a A0` is refused: A0 records no review.
- Fixed: the order of `lint`'s warnings about commits depended on the threads; they are listed newest commit first.
- Changed: the findings value of a description shows in lower case in `--json` (`**Minor.**` is `minor`), and git's errors name the git command instead of `-c`.
- Docs: the contract and "The exact form" say what the code does where they didn't: the findings line's looser form, an empty level line next to a filled one, wrapped box lines, the old template's A1 box in a landed commit, `pr-body` and the variables it reads, exit codes `2` for a shallow clone and `130`, symbolic links and ignored files in the review folder, clean filters for content that isn't committed. The JSON reference describes the file nodes of `report --tree --json` and which part the file-level values of `report --json` come from; the glob reference lists the literal characters.

## 0.25.2

- Added: `aisignoff pr-body` adds the line `Responsible person: @login` that a pull request opened by a bot account needs: with `--responsible LOGIN`, with a placeholder to fill in with `--bot`, and on its own when `gh` is signed in as a bot or a GitHub App. It goes below the template's comment that asks for it, else at the end, also of the fallback, and not when the text has one.
- Docs: the developer's guide (`aisignoff guide --role dev`) says that a pull request opened by a bot account names the human who reviews it on a `Responsible person` line. The rule was only in the documentation, so agents that had only the guide left it out.

## 0.25.1

- Added: `aisignoff pr-body` prints the pull request template GitHub would use, so that an agent that opens a pull request with `gh pr create --body` or the API, where GitHub fills in no template, starts from the same form a person does. It takes the repository's own template (`.github/`, the root or `docs/`, any case, or a `PULL_REQUEST_TEMPLATE/` folder with `--template NAME`), else the default in the `.github` repository of the owner the git remote names, and without either, or offline, prints the declaration as "Key: value" lines. The developer's guide (`aisignoff guide --role dev`) points at it.

## 0.25.0

The fixes of the independent review of 0.24.0 ([reviews/2026-11-27-v0.24.0-codex.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-27-v0.24.0-codex.md)) and the two counts left from the review of 0.23.0.

- Fixed: `badge --commits` read every commit message on today's scale, as written. In a repository with `version = 3` an `AI-Review: A1` trailer, the self-check of the scale before version 4, counted as an independent review, where the file badges count A0. Now the repository's scale and its `[[commits]]` entries count, an AI review whose reviewer is only a self-check counts as A0 and an A2 or A3 by only a model that wrote the change as A1, as the definitions say, and the job summary says how the levels were counted.
- Fixed: `badge --commits` counted the last of two conflicting levels in one message (`Human-Review: H0` and `H3` as H3), which `lint` rejects. That axis counts as `unknown` now, with a warning; the generation badge has an `unknown` share for it.
- Fixed: `diff` counted a symlink by the lines of its target text, so retargeting a link from a three-line target counted two removed and two added units. A symlink is one unit, as in the history.
- Fixed: a binary version replaced by text with only an insertion before it (the NUL moved past the probe) counted no removal; the binary version counts as one removed unit.
- Docs: how a pull request removes an unknown key from the default branch's `SIGNOFF.toml` (the check before the merge reads the default branch's rules, so a maintainer merges it past the check).

## 0.24.0

Badges of the merged changes, for the organisation's *Signoff-Badges* workflow, which counted them with its own parser.

- Added: `aisignoff badge --commits` counts the declarations of the commits on `HEAD`'s first-parent history (merged pull requests) instead of the files, and writes `ai-generation.json`, `ai-human-review.json` and `ai-review.json`, with the names, labels and colours *Signoff-Badges* publishes. It needs no `SIGNOFF.toml`. `--markdown` prints a summary for the job summary. A message is read as everywhere else in aisignoff, so the badges now agree with the check before the merge where the workflow's parser didn't: the highest ticked human review box counts (the workflow counted `unknown` when a lower box was left unticked), and "Key: value" lines count wherever they are in the message, not only in its last paragraph. The `AI-Verification: V0`–`V3` lines of the first policy and `AI-Review: A-` are still counted as the workflow did.
- The example workflows, the CI and docs workflows and the docs use the current major versions of the GitHub actions (`actions/checkout@v7`, `actions/setup-python@v7`, `actions/cache@v6`, `actions/upload-artifact@v7`, `actions/download-artifact@v8`, `actions/upload-pages-artifact@v5`, `actions/deploy-pages@v5`, `actions/create-github-app-token@v3`).

## 0.23.0

The fixes of the independent review of 0.22.0 ([reviews/2026-11-25-v0.22.0-fable.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-25-v0.22.0-fable.md)).

- Fixed: `diff.interHunkContext` in the git configuration, or `GIT_DIFF_OPTS` in the environment, joined or widened the hunks that aisignoff reads as a change's lines, so lines next to an edit took the change's levels before the merge. Both are kept out now. Levels change only before the merge, and only where one of them was set.
- Fixed: a file that git converts (`working-tree-encoding`, a filter such as Git LFS) and that a change edits, adds or renames was one unit before the merge and lines after it. It is read from `HEAD`'s blob when the work tree is as committed, as in a pull request's CI run.
- Fixed: `diff` without `[history]` or for a file under `precedence = "override"`, and `report --html --since`, counted every removed line of a binary file replaced with text; the binary version counts as one removed unit everywhere, as with `[history]` since 0.22.0.
- Fixed: a `HEAD` whose commit git can't read (a corrupt or missing object) passed `lint` as a repository without commits; it is a configuration error now (exit code `2`).
- Fixed: an `AGENTS.md` or `CLAUDE.md` that isn't UTF-8 made `guide --agents-md` and `init` end with an internal error (exit code `3`), `init` after it had written `SIGNOFF.toml`. They exit with `2` and a message, and `init` writes nothing then.
- Fixed: with `ignore-whitespace` (the default), `diff` counted a whitespace-only change as an added line, while the line keeps its owner. It compares with `-w` too now.
- The unknown-key messages of `[policy]` and of record files say that the key is a typo or a key of a newer aisignoff, as the others do.
- Docs: the contract and "The exact form" no longer say that a ticked human review box above an unticked one is an error (the highest ticked box counts, as everywhere else), that git's version is checked at the start of every command (it is checked wherever history is read), or that a key line needs a space after the colon.

## 0.22.0

The decisions D2 and D6 of the [1.0 contract](contract.md#decisions): keys, and a text file after a binary version of it.

- **Breaking:** every key of `SIGNOFF.toml` must be understood. An unknown key at the top level, in `[history]` or in `[review]` is a configuration error (exit code `2`), as it already was in entries, record files and `[policy]`. Before, it was a warning, so a typo such as `ignore-whitespce = false` passed plain `lint` and silently changed the levels. The message says that the key is a typo or a key of a newer aisignoff.
- Added: `requires-aisignoff = "X.Y"` at the top level of `SIGNOFF.toml`, the oldest release that understands the file. An older release stops with a message that names it, before it looks at the keys.
- **Breaking:** a text file's lines follow git's line diff also after a binary version of it, before the merge as after it. Before the merge, a text file that replaced a binary one counted as all new, while the landed history (`git blame`, which splits any content into lines) gave the lines it found in the binary version to the commit that added it, so the levels changed at the merge. Now both give those lines the levels of the commit that added the binary version, and `aisignoff diff` counts the binary version as one removed unit. A binary new side is still one unit.

## 0.21.0

The fixes of the [1.0 feasibility report](https://github.com/industrial-math/aisignoff/blob/main/reports/2026-11-25-1.0-feasibility.md): exit codes, the machine's git setup, and files that git converts.

- **Breaking:** aisignoff needs git 2.34 or later, and stops with exit code `2` on an older one. Before, git 2.23 to 2.30 ran without an error but read the order of record files and renames as empty, and the cache was off.
- **Breaking:** a `default-branch`, `ignore-revs-file` or `require-trailers-since` in `[history]` that names nothing (no such branch, file or commit of the default branch) is a configuration error, exit code `2`, for every command. Before, `lint` failed with `1` and `report` and `badge` went on with wrong data.
- **Breaking:** an internal error (a bug) exits with the new code `3`, with the traceback and where to report it, and a file that can't be read or written exits with `2` and a message. Before, both printed a traceback and exited with `1`, the code that says the declarations failed the check. A `SIGNOFF.toml` or record file that isn't UTF-8, or a `SIGNOFF.toml` that is a folder, is a configuration error.
- Fixed: the git configuration of the machine could change the levels of lines. `diff.indentHeuristic` is pinned, `git blame` runs with `--no-textconv` (a diff driver's text conversion moved lines, or stopped the run where git-crypt was locked), and replace refs (`refs/replace/`, local to a clone) are ignored. Levels change only where such a setting was in effect.
- Fixed: a file that git converts (`working-tree-encoding`, or a filter such as Git LFS) is read as git stores it. `diff` read the new side from the work tree, so a one-line edit of a UTF-16 file counted one added and three removed lines; a landed UTF-16 file was one binary unit instead of its lines.
- Fixed: a `SIGNOFF.toml` with a version above 4 says that it needs a newer aisignoff, instead of "'version = 4' is required".
- Fixed: the folder report's syntax colours took the language from the last word of a shebang line, so `#!/usr/bin/env -S python3 -X pycache_prefix=/tmp/sh` was Bash; the interpreter decides now.
- Fixed: `guide --skills DIR` resolved a relative `DIR` against `--root` instead of the current folder (the default, the repository's `.claude/skills`, is unchanged).
- Fixed: badge files are written as UTF-8 whatever the locale. `init` no longer suggests excluding `reviews/**`, which needs no declaration since 0.16.
- The blame cache is keyed by the git version too, so a CI cache written by another git isn't used.
- The docs give the exact form of "Key: value" lines and template boxes ([The exact form](contract.md#43-commit-messages-and-pull-request-descriptions)), and the rules of line resolution that were only in the code (binary content, renames of binary files, the order of reviews recorded in one commit, lines older than the history at hand). The JSON reference matches the output: `runs` is a list of pairs, the tree's `counts.*.files` are file counts, `diff`'s `before`/`after` are percentages, and `attested` has `commit` and `findings` for A1.

## 0.20.1

The fix of the major finding of the independent review of 0.20.0 ([reviews/2026-11-22-v0.20.0-codex.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-22-v0.20.0-codex.md)): binary content near the probe boundaries.

- Fixed: a file with a NUL byte between git's 8,000-byte probe and aisignoff's 16 KiB one is binary to aisignoff, so one unit, but git shows a text patch of it. When a change replaced such a file with text, the lines git saw as unchanged kept the levels of the commit that added the binary file, and `diff` counted only the lines git changed. Which side of a change is binary now follows aisignoff's rule on both sides, whatever git's patch shows (also for a binary file that `.gitattributes` gives a text diff); a binary side is one unit, and every line of a text side is removed or added.
- Fixed: the old side of a change was checked for binary content in its first 16,384 characters, not bytes. A text file with a NUL byte past the first 16 KiB, after multi-byte characters, counted as binary there, so a one-line edit of a `-diff` file made all its lines the change's. The check now reads bytes, as for the new side.

## 0.20.0

Syntax colours in the folder report's line view.

- Added: syntax colours in the line view of `report --html --with-source`, like GitHub's in light and dark mode. The report inlines a bundle of [highlight.js](https://highlightjs.org) 11.11.1 (about 105 KB) for 24 languages, only when it embeds the files' text; `scripts/vendor_highlight.sh` rebuilds it.

## 0.19.4

The fix of the independent review of 0.19.3 ([reviews/2026-11-21-history-0193-codex.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-21-history-0193-codex.md)): text files whose patch git leaves out.

- Fixed: a text file marked `-diff` or `binary` in `.gitattributes`, or given a diff driver with `binary = true`, counted as rewritten as a whole when one line of it changed (since 0.19.3; before, its changed lines could be the wrong ones). Its unchanged lines took the change's levels, and `diff` counted every line as removed and added. aisignoff now tells binary content from text by the content, as everywhere else, and reads the changed lines of such a text file from a text diff. A binary file replaced with text still counts as all new.
- Fixed: a `textconv` diff driver could move the changed lines. The changed lines are read from the file's own content.

## 0.19.3

The fixes of the independent reviews of 0.19.2 ([reviews/2026-11-21-pull57-codex.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-21-pull57-codex.md)) and of `history.py` ([reviews/2026-11-21-history-codex.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-21-history-codex.md)): a binary file replaced with text, and the cache.

- Fixed: when a change replaced a binary file with text, only the first line counted as the change's: the other lines took the levels of the commit that added the binary file. Every line of the text is now the change's, and `diff` counts all of them as added (and all the lines of a text file that a binary file replaces as removed).
- Fixed: the cache kept a stale commit for a binary or empty file or a symlink whose name starts with a newline. 0.19.2 dropped that first byte of the changed names.
- Fixed: after an upgrade to 0.19.2, a commit that 0.19.1 had cached wrongly for a file with a non-ASCII name was still used. The cache format changed: a cache from before 0.19.3 is not used, and the first run blames the whole history once. A CI cache restored by `restore-keys` needs no change.

## 0.19.2

The fixes of the independent review of the 0.19.1 codebase ([reviews/2026-11-21-full-codebase-codex.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-21-full-codebase-codex.md)): `gc` with quoted table headers, the cache and non-ASCII file names, symlinks, and empty files in `diff`.

- Fixed: `gc` could delete the wrong entry of `SIGNOFF.toml`. It didn't count an `[[attestations]]` or `[[commits]]` header with a quoted key, such as `[[ "attestations" ]]`, as an entry, so it deleted the table after it, and its check compared only the levels, so a live review that said the same as the dead one went instead (a reviewed file could drop from H3 to H1). `gc` now reads every header as TOML does, refuses entries it can't tell apart by line (an inline array) and leaves the file as it is, and checks the path, blob and commit of every entry it keeps before it writes.
- Fixed: with the cache, an edit of a binary or empty file or a symlink with a non-ASCII name kept the levels of the commit before it. The changed names are read as they are, not as git quotes them. A commit that only renamed such a file is also recognised now, so the file keeps the levels of the commit that last changed its content.
- Fixed: a symlink couldn't take a review of the whole file. `attest` hashed what it points to (or failed when that is missing), and `lint` called a review of a dangling symlink a record that covers no line. A symlink is now hashed as git stores it, its target text, whether or not the target exists.
- Fixed: `diff` didn't count an empty file as one unit once git tracked it: an empty file staged, committed or deleted counted as no line. It also counts the unit when an empty file gets lines or a file is emptied.

## 0.19.1

The fixes of the independent review of 0.19.0: the order of reviews after a revert, quoted table headers in `SIGNOFF.toml`, and `gc` with excluded files.

- Fixed: reverting an unrelated edit could clear a finding. A review saw the file as it was when it was recorded; when an edit was reverted later, the content it saw counted as the current file, so the review counted after a later review of the same lines and replaced its findings (a critical finding could show as F0). A version of the file now counts as new as when it was replaced, for reviews of a commit and of the whole file alike.
- Fixed: an `[[attestations]]` or `[[commits]]` header of `SIGNOFF.toml` with a quoted key, such as `[[ "attestations" ]]`, made the entries look as if they hadn't landed: a landed AI review from before findings failed `lint`, and the entries counted before the review folder, so an `attest --signoff` re-review didn't replace an earlier finding there. Quoted keys are read as TOML reads them. Entries that still can't be told apart by line (an inline array) have landed if the default branch's `SIGNOFF.toml` has them, and count before the review folder.
- Fixed: `gc` deleted the record of a commit that changed only a file that is now excluded, when the file was renamed since or the commit was the repository's first. The record now stays, and the lines keep their findings when the exclusion is lifted.

## 0.19.0

The fixes of the independent review of 0.18.0 ([reviews/2026-11-21-v0.18.md](https://github.com/industrial-math/aisignoff/blob/main/reviews/2026-11-21-v0.18.md)): the order of reviews, the protection of the review folder and the checks of the records. See [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-019-the-order-of-reviews).

- **Breaking:** AI reviews count in the order they were recorded, wherever they are: by the commit of the default branch that added the record file, or that added the entry to `SIGNOFF.toml`. Before, every entry of `SIGNOFF.toml` counted before every record file, so a re-review recorded with `attest --signoff` (the signoff request and `@signoff` workflows) could never clear a finding of the review folder. Levels of existing lines can change where both files review the same lines.
- **Breaking:** a review of a commit (`attest --commit`) no longer counts as the newest review. It saw the file as it was when it was recorded, so a review of the whole file recorded later counts after it. Before, an earlier commit review replaced the findings of a later whole-file review as soon as any other line of the file changed, so a critical finding could disappear.
- **Breaking:** `[review] dir` is protected in the check before the merge, like `exclude`: a pull request that changes it fails (`--allow-policy-change` lets it through). It decides which files need no declaration and which are add-only, so a pull request could leave code undeclared or rewrite an earlier review. The review folder of the base branch stays add-only even then.
- **Breaking:** only the `.toml` files directly in the review folder are record files. Files in its subfolders, such as the `pyproject.toml` of an A3 review's evidence, are never read; `lint` notes one that looks like a record file. Before, any TOML file below the folder stopped `lint` and `report` for the whole repository, and the add-only rule kept it there. `attest --to` names a file directly in the folder.
- **Breaking:** in the check before the merge, a record file the change adds names a report the change adds or modifies, or a link, like a pull request description. An earlier review's report or `README.md` no longer passes.
- **Breaking:** a change that adds a record file to the review folder and changes anything outside it fails the check before the merge. A record file next to the content raised the change's own lines without a review the check could see; a change's own AI review is declared in its description.
- **Breaking:** an AI review that a change adds to `SIGNOFF.toml` (an `[[attestations]]` entry, or a `[[commits]]` entry that gives `AI-Review`) is checked like a record file: A1–A3 give their findings, A2 and A3 a report that exists or a link. Entries that have landed are read as they are.
- Fixed: `gc` deleted the records of excluded files (and of commits that changed one), since excluded files are never resolved. They now stay, and keep their levels for when the exclusion is lifted.
- Fixed: for a record file that has landed, a missing report was reported as "isn't in this change: commit it with the pull request". It now says the report doesn't exist.
- Fixed: the check before the merge said that a change made by `aisignoff gc`, which only deletes record files, "only adds files to the review folder". It now says what the change does.
- The guides say that the check before the merge (not plain `lint`) fails a change that edits the review folder, that evidence goes into a subfolder, and that the dev agent never adds a record file.

## 0.18.0

Who writes what: `SIGNOFF.toml` is the file a person signs off, and the review folder holds the AI reviews. Agents no longer add to `SIGNOFF.toml`, and records that cover no line any more can be deleted. See [Who writes what](signoff-toml.md#who-writes-what) and [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-018-who-writes-what).

- **Breaking:** `attest -a` without `-H` writes a new record file in the review folder (`reviews/<date>-<commit or file>.toml`, or the one `--to` names) instead of appending to `SIGNOFF.toml`. `--signoff` appends it to `SIGNOFF.toml`, for a person who records it there; the signoff request and `@signoff` assistant examples pass it.
- New `aisignoff correct REV`: appends a `[[commits]]` entry to `SIGNOFF.toml`.
- New `aisignoff gc`: deletes the entries of `SIGNOFF.toml` and the record files of the review folder that cover no line any more (a deleted file, content that has changed since, a commit that owns no line). `lint` notes how many there are. The check before the merge lets a change delete such a record file from the add-only review folder.
- Fixed: an attestation of a file that was deleted since failed `lint`. In a record file of the review folder, which no change may edit, that could never be fixed. It now covers no line, which `lint` notes; an attestation of a path that was never in the history still fails.
- `guide --role dev` says that an agent never writes `SIGNOFF.toml`, and tells a person about a wrong declaration instead of correcting it.

## 0.17.0

Every line is worked out from the whole history again, and a cache makes that fast: `aisignoff freeze` and its snapshot are gone. See [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-017-no-snapshots).

- **Breaking:** `aisignoff freeze` and `SIGNOFF.snapshot.json` are removed. A snapshot kept the finished levels of every line, not the commit each line came from, so a review recorded after it missed the lines it was about: an attestation of a commit didn't reach them, and a whole-file review recorded before the freeze was applied again on top of it, which could replace newer findings (a major finding could show as F0 after a freeze). `lint` fails while a `SIGNOFF.snapshot.json` is there; [`unfreeze.py`](https://github.com/industrial-math/aisignoff/blob/main/examples/unfreeze.py) moves what it says into `SIGNOFF.toml` as `[[commits]]` entries and deletes it.
- New **blame cache** in `.git/aisignoff`: what `git blame` found at a commit of the default branch, so that the next run only blames the commits since. It holds facts about the history only, never levels, and gives the same results as a run without it; `AISIGNOFF_NO_CACHE=1` turns it off. On Django's history (1.1M lines), `lint` takes 7 s instead of 8 minutes, and 17 s after 300 new commits. Keep it in CI with `actions/cache`: see [The blame cache](cache.md).
- A `[[commits]]` entry for an old commit counts as soon as it lands; no `freeze --reset` is needed any more.
- A commit of the default branch whose message has the ticked boxes of the pull request template before version 4 is read as it was meant (its A1 box, the self-check, is A0) instead of failing. A pull request description with that template still fails.
- `[history] require-trailers-since` also accepts the commits up to it as they are: `lint` no longer warns that they look like pull requests and declare nothing. This replaces `freeze --allow-warnings` for that.
- A binary file or symlink that a commit only renamed keeps the levels of the commit that last changed its content.
- `convert-to-version-4.py` keeps the AI reviews of the commit messages so far with `[[commits]]` entries, instead of needing a snapshot first.

## 0.16.0

Reviews get rules of their own: a review is a record about the content, not content, so it lands in the review folder, needs no declaration, and never changes an earlier review. See [The review folder](reviews.md#the-review-folder).

- New **review folder** (`reviews/`, or `[review] dir`): its files need no declaration, as if excluded. A pull request that only adds files to it is a review, and its description needs no declaration.
- **Breaking:** the review folder is add-only. Before the merge, a change that modifies, deletes or renames a file in it fails, so an earlier review's report can no longer be replaced by a later one; record the later review in a new file. Files in `reviews/` that a repository declared are no longer declared; set `[review] dir = ""` to keep them.
- New **attestation files**: `.toml` files in the review folder with `[[attestations]]` tables, which record an AI review (A1–A3, its model and findings, nothing else) without touching `SIGNOFF.toml`. `lint` checks each entry like a reviewed pull request: its findings, and for A2 and A3 a report that exists or a link. Of two reviews of the same lines, the one added later counts.
- New **attestations of a commit**: `commit = "<sha>"` in place of `blob` covers only the lines that commit landed on the default branch and that are still there, in one file (`path`) or all of them. That is what a review of a pull request's diff covers, and a re-review of a fix attests the commit with the finding and the fix together.
- `attest --commit REV` writes such an entry, and `attest --to reviews/FILE.toml` writes a new attestation file instead of appending to `SIGNOFF.toml` (AI review only, never into a file that exists).
- `aisignoff guide --role review` explains the review pull request and the re-review of a fix; `--role dev` says that the author never touches the review folder and never clears a finding.

## 0.15.0

Back to 0.x: the format still changes almost every release, and 1.0 is kept for when it has stopped. 0.15.0 follows 1.0.0rc10 and has everything the release candidates have; they are yanked on PyPI. Pin `0.15.0` where you pinned a release candidate (a range such as `>=1.0.0rc6` doesn't include it). See [Versions](compatibility.md#versions).

- New `aisignoff guide --role dev|review`: a one-page brief for an AI agent that writes a change (what to declare, and that it never declares a review or findings for itself) or reviews one (read-only, the A1–A3 levels, the severity scale, the findings line and how it becomes F0–F3). The text comes with the installed version and ends with what the repository's `SIGNOFF.toml` sets. See [`guide`](commands.md#guide).
- `init` adds a short section to `AGENTS.md` (and to `CLAUDE.md`, if it exists) that points agents to `aisignoff guide`; `--no-agents-md` skips it, and `guide --agents-md` adds it to a repository that already has `SIGNOFF.toml`.
- `guide --skills` writes the two briefs as Claude skills, `aisignoff-dev` and `aisignoff-review`.

## 1.0.0rc10

Fixes from an independent review of 1.0.0rc9, and A1 gives its findings.

- **Breaking:** A1 gives its findings too, so that a context-free check by the same model is a reference for what a different model finds at A2 and A3. Before the merge, a description that declares A1 needs the line `AI-Review-Findings:` (but no report), `attest -a A1` needs `--findings`, and an A1 review sets the findings level of the lines it covered like A2 and A3. A landed A1 commit without the line leaves its lines at F-. The signoff request form and the `@signoff` assistant need the findings for A1 too. See [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#a1-gives-its-findings).
- Fixed: where two reviews cover a line, the findings (and the reviewer, on a tie of levels) came from the attestation written last in `SIGNOFF.toml`. An older review recorded later with `attest --at` replaced the findings of a newer review, so a major finding could disappear. Now the review of the newer content counts.
- The example workflows `signoff-request.yml` and `signoff-assistant.yml` and the issue form ask for the findings of an A1, A2 or A3 review and pass them on (`--findings`, or `AI-Review-Findings` in a `[[commits]]` entry). With 1.0.0rc9 they could no longer attest A2 or A3.
- `diff` lists the findings of an attestation of A1, A2 or A3 (`A2, findings: major`; `findings` in `--json`).
- `init` refuses `--findings`, `--assisted-by`, `--reviewed-by` and `--ai-reviewed-by` without the levels; before, they were silently ignored.
- Docs: the `report --tree` example shows the Findings column, the attestation example in [History](history.md) gives `--findings`, and `signoff-badges.yml` lists the findings badge.

## 1.0.0rc9

A review's findings are recorded, not a threshold: the reviewer only reviews and changes nothing, and reports show what the last independent review of each line found as a fourth axis, in place of the review gap. See [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-the-findings-axis).

- New **findings axis** in `report` (summary, `--tree`, `--json`, `--html`), `diff` and `badge`: `F0`–`F3` for the highest finding that the last independent AI review (A2 or A3) of a line left open (`none` and `trivial` are F0, `minor` F1, `major` F2, `critical` F3), and `F-` where no such review has covered the line since it last changed. A review sets the lines it covered: the commit that lands a reviewed change, an attestation of A2 or A3 for its whole file, a `[[commits]]` entry with `AI-Review-Findings`. A change without a review leaves the other lines as they were, and the lines it touches go back to `F-`, so a fix is unreviewed until the next review. See [Findings](levels.md#findings-f0-to-f3).
- The HTML report's **Review gap** axis is replaced by **Findings**, and its header shows two flags: the share of lines without independent AI review (`F-`) and the share with an open major or critical finding (`F2`, `F3`). The gap followed from generation and human review anyway.
- **Breaking:** a finding of any severity passes `lint`, before the merge and in a landed commit. `[review]` `recheck` is no longer read (a warning until it is removed), a pull request no longer counts a change of `[review]` as a change of the rules, and `init --recheck` (unreleased) is gone; `init --history` stays.
- `AI-Review-Findings` is a key of annotations, `[[commits]]` and `[[attestations]]` in `SIGNOFF.toml` (only next to `AI-Review`), and `annotate` and `attest` take `--findings`. `attest -a A2` or `-a A3` needs it.
- `report --json` gives each file and part its `Findings` level, and `AI-Review-Findings` where a review gave one. `aisignoff badge` also writes `aisignoff-findings.json`.
- Snapshots are written under rules 3, with the findings of each line. A snapshot of rules 2 is accepted as it is; its frozen lines are at `F-` until `freeze --reset` or an attestation.
- `init --history` turns on `[history]`, so that a workflow can set up a repository with its organisation's defaults in one command (with the levels left `TODO`).
- Fixed: `diff` didn't list a new attestation of a file whose content was attested already at BASE, such as an AI review added after a human review of the same content. Attestations are now compared by path, blob and declaration, and a repeated entry counts once per copy.

## 1.0.0rc8

Fixes from two independent reviews of 1.0.0rc7, mostly in the record of an A2 or A3 review. See [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-100rc8).

- **Breaking:** in the check before the merge, the report that `AI-Reviewed-by` names must be a file that the pull request adds or modifies, inside the repository, or a link. Before, any file that existed passed: an earlier review's report, `README.md`, or a path outside the repository. A report path may contain spaces, and A2 or A3 that names a report but no model before it fails.
- A severe `AI-Review-Findings:` in a landed commit no longer needs a `[[commits]]` entry to clear it: a later change that modifies one of that commit's files and declares a new review of A2 or A3, with a lower finding, clears it, and so does an attestation for the lines it covers. The error says so.
- A landed commit's `AI-Review-Findings:` is judged by the `[review]` `recheck` of the `SIGNOFF.toml` it landed on (its first parent's). Tightening the threshold on the default branch, also in the pull request that does it, no longer fails earlier commits.
- `AI-Review-Findings:` is read only next to A2 and A3, so a template's line filled in with `n/a` or `-` no longer fails an A0 or A1 pull request. With several lines, the most severe value counts (before, the last one did, so `critical` and then `none` passed). A trailing full stop and a key in bold or in a list item are accepted.
- `examples/inline-tags-to-toml.py` runs on `SIGNOFF.toml` version 3 and writes the tags on that scale, so that tags are moved first and `convert-to-version-4.py` converts them with the rest. The documented order of 1.0.0rc7 (convert first) raised A1 and A2 tags of version 3 by one level.
- **Breaking:** a pull request can't change the entries of `.git-blame-ignore-revs` (or `[history]` `ignore-revs-file`) without `--allow-policy-change`: they give lines back to other commits, as `[history]` does.
- The different-model check splits names at hyphens and slashes and ignores vendors, tools and modes, so `claude-opus-5-5`, `anthropic/claude-opus-5.5`, `Claude Code (Opus 5.5)` and `Claude Opus 5.5 Thinking` are the model that `Claude Opus (Anthropic)` wrote with, and an `Assisted-by` value can list several models. A family name alone (`Claude`) doesn't make a reviewer the same model.
- Fixed: "independent of the generating session", "not the same session" and similar words counted as a self-check, in `AI-Reviewed-by` and in a customised A1 box.
- The check that a change to version 4 converts its entries compares the AI review each file gets before and after, so it also finds an annotation whose `path` is written another way (`src/**` for `**`), and a `[[commits]]` entry whose hash has another number of digits.
- The pull request description is read on the AI review scale of the base branch, like its other rules: a pull request that changes `version` from 4 to 3 is still checked for its findings line and report.
- A landed A2 or A3 commit with a line that looks like `AI-Review-Findings:` but isn't (`AI-Review-Finding: major`) gets a warning, since the line isn't read.
- In a repository still on `version = 3`, A2 and A3 from the ticked boxes of today's template give their findings line and report before the merge.
- The README and the front page of the documentation no longer mention declarations in header comments.

## 1.0.0rc7

aisignoff now takes everything it knows from `SIGNOFF.toml` and from git (commit messages, pull request descriptions, blame), and never from the content of a file. That ends two things: the report check of 1.0.0rc6, which read the findings out of review reports, and inline tags. See [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-100rc7-no-declarations-in-files).

- A ticked human review box above an unticked one is no longer an error in the check before the merge (it was since 1.0.0rc6): the highest ticked box counts, as for the other axes.
- **Breaking:** inline tags (a declaration in a header comment of the file) are no longer read, and `annotate --inline` is gone. Move them into `SIGNOFF.toml` with `examples/inline-tags-to-toml.py`, run with 1.0.0rc6, before you upgrade. The source `inline` no longer appears in reports.
- **Breaking:** `lint` no longer reads review reports, and the `reports` key of `[review]` is gone (an unknown key now: a warning). How a report looks, and whether it is in order, is up to the repository; `examples/review-report.md` is a template to start from, with problems outside the change kept in a section of their own.
- **Breaking:** a commit message or pull request description gives the highest severity that a review found in the change itself in a line `AI-Review-Findings:` (`none`, `trivial`, `minor`, `major` or `critical`). In the check before the merge, A2 and A3 need it. A severity from `[review]` `recheck` on fails, also in a landed commit: such a finding needs a new review.
- **Breaking:** in the check before the merge, A2 and A3 need their report attached: `AI-Reviewed-by` names a file that is in the change, or a link.
- **Breaking:** a pull request can't change `[review]` or `version` of `SIGNOFF.toml` any more, as it can't change `[policy]`: the base branch's `recheck` applies, and `--allow-policy-change` covers both. A change to version 4 that leaves the AI review of an existing entry as it was written fails in any case, since it would raise that level without a review.
- **Breaking:** model names are compared by their words, without vendor and version, for "A2 and A3 need a different model": `Claude Opus 5.5 (Anthropic), new session` and `Opus` are the model that `Claude Opus (Anthropic)` wrote with. Before, only the same text counted, which the names of the template's model boxes almost never were. "Same session" and "generating session" count as a self-check.
- A repository with `version = 3` reads the ticked boxes of today's pull request template on today's scale, so the template can change before the repository changes over. Before, its A1 box was read as A0.
- Fixed: a model name typed after `Model:` that contained "selfcheck" made the box count as the old template's.
- Fixed: `convert-to-version-4.py` no longer lists files with inline tags. Fixed: it refused a file with `#` or `]` inside a reviewer's name, or stopped with a traceback.

## 1.0.0rc6

The AI review scale changes, so that both review scales are cumulative and the AI review counts only review that is independent of the session that wrote the content ([Levels and rules](levels.md), with definitions for code and for research and writing). Existing repositories keep working and keep their levels: [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#to-signofftoml-version-4-the-ai-review-scale-of-100rc6).

- **Breaking:** the AI review levels mean something else. **A0** is no independent AI review (the self-check of the generating session is part of generating), **A1** a context-free check by a new session, **A2** that check by a different, capable model, with one committed review report, **A3** a validation by a different, capable model with new evidence, committed with the report. Before, A1 was the self-check, A2 the new session and A3 an extensive review by a different model.
- **Breaking:** `SIGNOFF.toml` is `version = 4`. A file with `version = 3` is still read, as the scale before: its levels, and those of inline tags, commit messages, pull request descriptions and snapshots of earlier rules, are taken over (A1 to A0 without a reviewer, A2 to A1), and `lint` adds a note. `annotate` and `attest` refuse until the file is converted, with the new `examples/convert-to-version-4.py`. Snapshots are written under rules 2.
- **Breaking:** the built-in rules "G1–G3 need at least A1" and "G0 can't be A1" are gone, and with them the special cases of `[policy]` (A1 for G0 meant A2) and of lines (A1 didn't reach hand-written lines). A policy minimum now means the same for every generation level.
- **Breaking:** `lint` fails on A1–A3 whose `AI-Reviewed-by` names only a self-check, on A2 or A3 whose `AI-Reviewed-by` names only models from `Assisted-by`, and, with version 4, on a ticked A1 box of the old pull request template.
- **Breaking:** in the check before the merge (`lint --declare-from`, with version 4), a ticked human review box above an unticked one is an error: the levels build on each other.
- **Breaking:** the `"*"` minimum of `[policy]` also applies to a declaration whose generation is missing or `TODO`. Before, such a declaration was checked against no minimum.
- Fixed: an attestation could lower a review. For lines whose commit declares nothing, an attestation replaced the review of the file-level declaration, also with a lower one. Now the higher counts.
- New `[review]` table with `recheck` (default `"major"`): the severity from which a review's finding needs a new review after its fix, on a scale of trivial, minor, major and critical defined in [Severity](levels.md#severity).
- **Breaking:** `lint` fails on a committed review report (`[review]` `reports`, by default the Markdown files in `reviews/`) that lists a finding from that severity on: the finding is fixed, the change reviewed again, and the new report replaces the old one. A report lists its findings as list items or headings that start with the severity, such as `- **minor:** …`.
- In a ticked template, A2 and A3 need the reviewing model after `Model:`; A1 without one names the models that wrote the change, as a new session.
- The issue form of the signoff request and the `@signoff` assistant use the new wording. The assistant's pull requests declare G1 with A0.
- New example: the `@signoff` assistant (`signoff-assistant.yml`), which turns a request in plain words in an issue or comment into the answers of the signoff request form with the Claude API, asks in a comment for what is missing, and hands complete answers to `signoff-request.yml`, which now also runs through `workflow_call` (removed in 0.28.3; maintained in [industrial-math/agent](https://github.com/industrial-math/agent)). Optional: needs the secret `ANTHROPIC_API_KEY`.

## 1.0.0rc5

- **Breaking:** `lint` checks every `[[commits]]` entry against the built-in rules and the `[policy]`, as the declaration of its commit corrected by the entry, also when that commit owns no line that is checked. Before, an entry was only checked through the lines it owns, so one for a commit that changed only `SIGNOFF.toml`, or whose lines are gone, passed whatever it said (seen in a signoff request that recorded G3/H0/A1 under a policy that needs H1 and A2 for G3).

## 1.0.0rc4

- **Breaking:** with `--allow-policy-change`, the pull request is still checked under the base branch's `[policy]`, not its own, so a pull request can't lower the bar for itself; the new policy applies to the pull requests after it. In 1.0.0rc3 a maintainer's pull request that lowered the policy was checked under the lowered one and passed.
- With `--allow-policy-change`, `lint` says that the change alters `[policy]`, `exclude` or `[history]`, or removes `SIGNOFF.toml`, instead of saying nothing.

## 1.0.0rc3

`lint --declare-from` becomes the whole check of a pull request before its merge, so a separate check of the description isn't needed ([Checking the pull request description](pull-requests.md)). How landed commits are read is unchanged.

- **Breaking:** with `--declare-from`, the description must be complete on its own (levels, names, built-in rules, policy), also for a pull request that changes no declared line, such as one that changes only `SIGNOFF.toml`.
- **Breaking:** with `--base`, the base branch's `[policy]` applies, and a change to `[policy]`, `exclude` or `[history]`, or removing `SIGNOFF.toml`, fails unless `--allow-policy-change` is given.
- A pull request opened by a bot (`--author` ending in `[bot]`) must name a human with `Responsible person: @login`, who is then the reviewer.
- In a repository without `SIGNOFF.toml`, `lint --declare-from` checks the description alone.
- `report --json --declare-from` adds `pull_request`: what the description declares and what is wrong with it.
- New example: an issue form and workflow that turn a request into a pull request that changes `SIGNOFF.toml`, written with `annotate` or `attest` or as a `[[commits]]` entry, for the requester to review and merge, without AI, as `github-actions[bot]` or your own GitHub App ([Signoff requests from issues](ci.md#signoff-requests-from-issues)).

## 1.0.0rc2

Removes what was kept for repositories from before version 3 of the format, so 1.0 reads only the current one. Allowed in a release candidate by the [compatibility](compatibility.md) promise, which starts with 1.0.0.

- **Breaking:** `aisignoff migrate` is gone. Convert old repositories once with `uvx aisignoff==1.0.0rc1 migrate` before upgrading ([Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#from-aidecl-or-format-version-1-or-2)).
- **Breaking:** `AIDECL.toml` is no longer read in place of `SIGNOFF.toml`. While one exists, every command stops with an error that says how to convert it.
- **Breaking:** inline tags of format version 1 (`AI-Verification`, `Tested-by`, `Verified-by`) are no longer recognised, so a file tagged only with them has no inline declaration.
- `SIGNOFF.toml` of versions 1 and 2 and the old level `A-` get the plain errors for an unsupported version and an invalid level, pointing to 1.0.0rc1 instead of `migrate`.

## 1.0.0rc1

The first release candidate for 1.0. It fixes what the 1.0 readiness review found; 1.0.0 is meant to follow from the same code once it has run unchanged for a while.

- A snapshot records the `"rules"` it was written under: a number raised only by a release that changes the levels some line gets. A snapshot of other rules, such as one written by 0.11 to 0.13, is accepted as it is on the default branch (`freeze --check` notes it, instead of failing), and fails as a change. Archives compare with full commit hashes, so 0.13's short ones pass. Land a snapshot of an older version before raising the version CI pins ([Migrating](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#from-011-or-earlier-with-history)).
- **Breaking:** an unknown top-level or `[history]` key in `SIGNOFF.toml` is a warning instead of an error, so a setting of a later 1.x doesn't stop an older install (`lint --strict` fails on it).
- **Breaking:** `lint` fails in a shallow clone when `[history]` is enabled, instead of falling back to the file-level declarations: a checkout without `fetch-depth: 0` would pass without the line-by-line check.
- In CI, the default branch is also found by the name GitHub Actions' event gives. When none is found, `lint --declare-from`, `--base` and `--landed` fail instead of checking nothing.
- A commit on a pull request's branch that says only a higher `AI-Generation` takes the model the pull request names. When nothing names one, the error names the commit.
- On the default branch, a snapshot deleted or put back to an older one fails `lint` against the commit below (and every commit of the push on GitHub Actions).
- `lint` warns about an entry of `.git-blame-ignore-revs` that declares levels, is a merge or looks like a pull request, and about a pull request merged into another one whose description declares a higher `AI-Generation` than the outer one.
- `freeze` refuses a commit that isn't on `origin`'s default branch yet, and says which earlier `--reset` files a second run before committing leaves frozen.
- `report --json | head` no longer prints a traceback. git runs with `LC_ALL=C`.
- The keys of the `--json` outputs are [documented](report.md#json-output) and pinned by a test.
- This repository's snapshot is written again under the current rules.

## 0.14.0

- A second snapshot no longer fails `lint` when a line moved, or came back as it was, between the two. `lint` now checks a changed `SIGNOFF.snapshot.json` by [working it out again](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/cache.md#snapshots-up-to-016) at its commit, in a temporary worktree, instead of comparing it with the snapshot before it. This catches any hand edit, including names, new lines and the archive.
- New `aisignoff freeze --check` runs that check on its own.
- New `aisignoff freeze --reset FILE...` works files out from history again instead of keeping their frozen levels: to correct a frozen generation with a `[[commits]]` entry, or to apply a changed annotation. It replaces removing a file's entry from the snapshot by hand, which `lint` now rejects.
- The `[[commits]]` and `[[attestations]]` entries that `freeze --prune` archived count wherever levels are worked out from history: files the snapshot doesn't have (also ones included later), files worked out again, and files whose blob doesn't match.
- `--landed` on a release branch that merged the default branch keeps the levels of the lines that came from it, instead of giving them to the merge.
- `lint` notes `[[commits]]` entries for commits from before the snapshot, which change no frozen line by themselves.
- Smaller fixes: `freeze --prune` keeps the comment above the next table; a partial `[[commits]]` entry for a commit that declares nothing says how to raise a review with `attest`; the warning about undeclared pull requests names `aisignoff freeze --allow-warnings`.
- The check compares levels and names, and checks a snapshot whatever version wrote it: another version that works levels out differently fails. A snapshot that can't be checked fails too, also in `freeze --check`.
- A changed snapshot can't go back: an older commit than the default branch's snapshot, or dropped archived entries (by an older snapshot put back, a deleted one, or one taken afresh) fail `lint`.
- git runs with the settings that change levels pinned, and blame clears a personal `blame.ignoreRevsFile`, so a personal git config can't make an honest snapshot fail the check.
- `freeze --prune` archives each commit with its full hash; an archived hash that is ambiguous is reported.
- On GitHub Actions, a snapshot changed by any commit of a push is checked, not only by the last one.
- `freeze` can run again before the snapshot is committed, and starts from the committed one.
- The note about `[[commits]]` entries from before the snapshot counts only entries added since it was taken.

## 0.13.0

- **Breaking:** an attestation records reviews only. `attest -g` is gone, and an `AI-Generation` in an existing `[[attestations]]` entry no longer counts (`lint` warns). Correct the generation of a commit with a `[[commits]]` entry.
- New `aisignoff freeze --prune` moves the `[[commits]]` and `[[attestations]]` entries of `SIGNOFF.toml` into an `archive` in `SIGNOFF.snapshot.json`: [the snapshot has their levels](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/cache.md#snapshots-up-to-016), so `SIGNOFF.toml` starts afresh after each freeze.
- `lint` fails when a snapshot changes lines that the snapshot before it already had, other than raising a review that an attestation gives. This catches a snapshot edited by hand.
- `lint` warns about commits that look like pull requests ("Merge pull request #12 …", "… (#12)") and declare nothing, in one line (`--strict` fails).

## 0.12.0

- **Breaking:** [one owner per line](history.md#one-owner-per-line). The commit that lands a line on the default branch (a direct commit, a squash commit, or a pull request's merge commit) declares it. Commits and pull requests inside it no longer declare reviews. A commit inside a merge can still say a higher `AI-Generation` for its lines; a lower one, such as G0 in a pull request declared G3, needs a `[[commits]]` entry, since it takes the AI review requirement off the lines. This replaces "generation from the most specific declaration, reviews from the highest" of 0.10, the warnings about raised reviews, and the special handling of pull requests merged into each other. See [Upgrading](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md#from-011-or-earlier-with-history) to keep the levels of existing code.
- New [`aisignoff freeze`](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/cache.md#snapshots-up-to-016) writes `SIGNOFF.snapshot.json`, the levels of every line as of a commit of the default branch. Lines that don't change keep them, whatever later versions or settings would work out, and history is only read from that commit on.
- **Breaking:** lines that aren't on the default branch yet (a feature branch, a pull request's merge preview, uncommitted changes) are the diff against it, and fail nothing on their own. Without a declaration for the change they show the generation their commits say, and their reviews as undeclared. The merge preview is no longer recognised by its subject and `GITHUB_EVENT_NAME`. New setting `default-branch` in `[history]`.
- New `lint --declare-from FILE`, `report --declare-from FILE` and `diff --declare-from FILE` read a pull request description as its merge or squash commit's message will be read; `lint` then checks that it is complete. `diff` accepts `TODO` levels. A declaration for a pull request into another branch than the default one isn't applied. [`signoff-pr-diff.yml`](ci.md#example-workflows) no longer imports aisignoff's Python modules.
- **Breaking:** a pull request template with no generation or human review box ticked, and a level line left empty (`Human-Review:`), are a `TODO` that `lint` reports, instead of silently taking the file-level declaration.
- New setting `undeclared = "error"` in `[history]`: every commit that lands lines on the default branch must declare them.
- New `--landed` for `lint`, `report` and `badge`: `HEAD` is checked as a commit of the default branch. A merge queue's run on GitHub Actions (`merge_group`) is recognised by itself, so the commit that will land is checked as in 0.11; release branches need the option.
- **Breaking:** `report`, `diff` and the badges count "undeclared" per axis. An error about one axis (a missing `AI-Reviewed-by`, a `TODO` human review, a level below the policy) no longer makes the other two axes undeclared. The numbers of repositories with invalid declarations change accordingly.
- `attest --at REV` of content from before the snapshot raises the frozen lines that content had. `attest` refuses a file declared with `precedence = "override"`, where it had no effect.
- `freeze` refuses when `lint` has warnings (`--allow-warnings` overrides) and prints what stands in its way. `lint` also fails when a snapshot's runs don't cover a file's lines. Files the snapshot doesn't have are resolved from history.
- `lint` warns about reverts (also through a pull request) and `git pull` merges that own lines without declaring them, and about `[[commits]]` entries that give a review to a commit inside a pull request (`--strict` fails).
- `report --json` says where each level of a part comes from (`kinds`) and whether the part has landed (`advisory`).
- **Breaking:** the `--json` output of `report` and `diff` starts with `"format": 1` and `"aisignoff"` (the version that wrote it). `report --json` is now an object with the files under `"files"`, instead of a bare list. Change `json.load(f)` to `json.load(f)["files"]`; the [example workflow](ci.md#example-workflows) does this already.
- New [Compatibility](compatibility.md) page: what is meant to stay stable and what may still change.
- This changelog.

## 0.11.0

- [Folder report](report.md): each axis has its own colour ramp, whose hue shifts as it darkens, the same in light and dark mode.
- The review gap is a fourth axis in the sunburst, the line view and the table.
- The new *Average* folder colour is the default: a folder is coloured between the steps by its weighted average level.
- Fixes from the review of 0.10.1.

## 0.10.1

- Fixes from the review of 0.10.0, among them A1 on human-written lines, Markdown that hid a declaration, `diff --declare` on the branch itself, `git log` read NUL-separated, the rebase merge preview and `push` events.
- A review raised by a commit inside a pull request is kept, and `lint` warns about it (`--strict` fails).

## 0.10.0

- Declarations per axis: generation comes from the most specific declaration (attestation, branch commit, inner merge, landing commit), reviews take the highest.
- A commit that declares some axes but leaves one out is an error.
- New settings `merge-method` and `ignore-whitespace` in [`[history]`](history.md).

## 0.9.0

- A merge commit declares the lines of its branch; the branch's own commits override it per axis.
- A commit uses either trailers or checkboxes, not both.

## 0.8.0

- [Line by line](history.md) declarations read the ticked boxes of the pull request template in squash commits, so `SIGNOFF.toml` no longer needs an annotation per pull request.

## 0.7.1

- Fixes from the review of 0.7.0.

## 0.7.0

- Line view in the HTML report: `--with-source` embeds the files, `--since BASE` marks what changed.

## 0.6.0

- [Line by line](history.md) declarations from git history: `[history]`, commit trailers, `[[commits]]` and `[[attestations]]`.
- New commands `attest` and `diff`.

## 0.5.0

- [Folder report](report.md): `report --tree` and `report --html`.
- [Example workflows](ci.md#example-workflows) and a pre-commit hook.
- Documentation built with Zensical.

## 0.4.x

- Renamed from `aidecl` to aisignoff, with `SIGNOFF.toml` instead of `AIDECL.toml`, and published on PyPI. `aisignoff migrate` renames the old file and converts declarations from versions 1 and 2 of the level scale.
- Documentation site on GitHub Pages.
