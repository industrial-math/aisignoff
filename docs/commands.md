# Command reference

This page is for anyone who runs AIsignoff by hand, in a script or in CI. It lists every command and option with what it does. The concept pages explain the ideas behind them: [levels](levels.md), [how a line gets its levels](history.md), [reviews](reviews.md) and [the check before the merge](pull-requests.md).

```bash
aisignoff --root . lint
```

| Command | What it does |
|---|---|
| [`init`](#init) | create `SIGNOFF.toml` |
| [`annotate`](#annotate) | declare files in `SIGNOFF.toml` |
| [`lint`](#lint) | check that every file has a valid declaration |
| [`check-pr`](#check-pr) | check a pull request: two results, Candidate and Protection |
| [`protect`](#protect) | compare the protected settings of two commits |
| [`report`](#report) | summaries, the folder tree and the interactive report |
| [`diff`](#diff) | the levels of the lines changed since a commit |
| [`attest`](#attest) | record a review: of whole files, of the lines of a commit, or of the change on this branch (`[history]`) |
| [`correct`](#correct) | correct the declaration of a commit (`[history]`) |
| [`gc`](#gc) | delete the records that cover no line any more (`[history]`) |
| [`badge`](#badge) | write shields.io badge files |
| [`guide`](#guide) | the brief for an AI agent that writes or reviews a change |
| [`pr-body`](#pr-body) | print the pull request template to fill in |
| [`template`](#template) | write the pull request template with the model boxes of the gate's ranking |

## Global options

Global options go before the command.

| Option | Effect |
|---|---|
| `--root DIR` | run on the project in `DIR` (default `.`), the folder with `SIGNOFF.toml` |
| `--version` | print the version and exit |
| `-h`, `--help` | print the help of AIsignoff, or of a command after its name, and exit |

- **Full names only.** An abbreviation such as `--decl` for `--declare-from` is a usage error (exit code `2`). The short forms are `-g`, `-H`, `-a` and `-h`. `--option=value` works too.
- **Text in the locale.** A name or other text on the command line that the locale can't decode is refused (exit code `2`). Set a UTF-8 locale such as `LC_ALL=C.UTF-8` for names that aren't ASCII ([Known limitations](limitations.md#supported-environment)).

## Exit codes

| Code | Meaning |
|---|---|
| `0` | the command did what was asked. For `lint`: at least one file was checked and nothing blocks; lines that haven't landed can still lack a declaration |
| `1` | a check found a problem: `lint` or Candidate of `check-pr` (an invalid gate file of the repository included), a protected change for `protect`, or a review-folder reconfiguration that `attest --self` refuses |
| `2` | the command couldn't run: a usage error, an invalid or unreadable `SIGNOFF.toml` or record file, a setting that names nothing, an inherited gate that can't be reached or used, a file that can't be read or written, a shallow clone with `[history]`, git missing or older than 2.34 where history is read |
| `3` | an internal error: a bug in AIsignoff, with a traceback and where to report it |
| `130` | interrupted (Ctrl-C) |

These are the only exit codes, also of a command that a later release adds. `report`, `diff` and `badge` exit `0` when they ran, whatever the declarations are. [Contract 6.2](contract.md#62-exit-codes) has the full table and where each command shows a failure.

## Level options

`init`, `annotate`, `correct`, `attest` and `diff` take a declaration as options:

| Option | Value | Taken by |
|---|---|---|
| `-g`, `--generation` | `G0` to `G3` | `init`, `annotate`, `correct`, `diff` |
| `-H`, `--human` | `H0` to `H3` | `init`, `annotate`, `correct`, `attest`, `diff` |
| `-a`, `--ai` | `A0` to `A3` | `attest`; `init` and `annotate` without `[history]` |
| `--assisted-by TOOL` | the AI that wrote it (G1 to G3); repeatable | as `-g` |
| `--reviewed-by PERSON` | the responsible person; repeatable | as `-H` |
| `--ai-reviewed-by MODEL` | the AI that reviewed it (A1 to A3); repeatable | as `-a` |
| `--findings SEVERITY` | `none`, `trivial`, `minor`, `major` or `critical`: the most severe finding of an AI review of A1 to A3 | as `-a` |
| `--report PATH` or `--report URL` | the report of an AI review, required for A2 and A3 | `attest` |

**Where the AI review goes.** With `[history]`, `SIGNOFF.toml` never declares an AI review ([Who writes what](signoff-toml.md#who-writes-what)): `init`, `annotate` and `correct` refuse `-a`, `--ai-reviewed-by` and `--findings`, and `attest -a` writes a record file of the review folder. Without `[history]` ([static mode](signoff-toml.md#two-modes)), `init` and `annotate` take them and write `AI-Review = "A0"` without them; `attest` and `correct` are refused. `diff` takes generation and human review only.

What a complete declaration needs (the names each level asks for) is on [Levels and findings](levels.md#what-a-valid-declaration-needs).

## Options for pull requests and branches

[`check-pr`](#check-pr) has its options in its own section. These are for the other commands:

| Option | Taken by | Effect |
|---|---|---|
| `--declare-from FILE` | `diff` | declare the change that hasn't landed from its pull request description (`-` for standard input), read as the message of its merge or squash commit |
| `--author NAME` | `diff` | with `--declare-from`: the pull request's author, whom the human review of ticked template boxes is by |
| `--landed` | `lint`, `report`, `badge` | with `[history]`: take `HEAD` as a commit of the default branch, and its first-parent history as the default branch's. For a merge queue's commit (recognised by itself on GitHub Actions) or a release built from the default branch |

Without `--landed`, the lines of a branch that haven't landed are [advisory](history.md#lines-that-havent-landed-yet): they fail nothing on their own.

## init

```bash
aisignoff init --history
aisignoff init -g G0 -H H1 --reviewed-by "Jane Doe" --history
```

Creates a commented `SIGNOFF.toml`. Refuses if the file exists.

| Option | Effect |
|---|---|
| `--history` | turn on [history mode](signoff-toml.md#two-modes): write a `[history]` table, and `.github/aisignoff-gate.toml` unless it exists |
| `-g`, `-H` and their names | both or neither: an active annotation for `**`. Without them, the annotation is a commented example that a person fills in |
| `-a`, `--ai-reviewed-by`, `--findings` | without `--history` only: the annotation's AI review (default `A0`) |
| `--no-agents-md` | don't touch `AGENTS.md` and `CLAUDE.md` |

- **The gate file.** Where the organisation has a default gate, or it can't be read, the example catch-all rules are written as comments, so that they don't replace the inherited ones. Otherwise the `[[develop]]` and `[[review]]` rules for `**` are active ([The gate](gate.md)).
- **Agents.** It adds a short section to `AGENTS.md` (created if missing) and to an existing `CLAUDE.md`, between `<!-- aisignoff:begin -->` and `<!-- aisignoff:end -->`, that tells AI agents to run [`aisignoff guide`](#guide).
- **The commented example annotation.** Once files have landed, `lint` fails until a person fills it in, unless the files' commits declare them. With `--history`, in a repository without commits, `lint` only notes the lines that aren't declared yet; in static mode it fails until the annotation is filled in.

## annotate

```bash
aisignoff annotate src/ -g G0 -H H1 --reviewed-by "Jane Doe"
aisignoff annotate "vendor/**" -g G0 -H H0 --reviewed-by "Jane Doe" --precedence override
```

Appends one `[[annotations]]` entry for all `PATHS`: files, folders or quoted globs. `-g` and `-H` are required, and the declaration must be complete.

| Option | Effect |
|---|---|
| `-g`, `-H` and their names | the generation and human review |
| `-a`, `--ai-reviewed-by`, `--findings` | without `[history]` only: the AI review (default `A0`) |
| `--precedence closest` | the default: with `[history]`, the commits that wrote a line declare it, and the annotation the rest |
| `--precedence override` | the annotation alone declares the files, as a whole |

With `[history]`, the declaration must also meet the [gate's](gate.md) minimum levels. See [Annotations](files.md#annotations).

## lint

```bash
aisignoff lint --strict --max-files 20
aisignoff lint --landed
```

Fails (exit code `1`) if a file lacks a valid declaration, or if no file was found. It reads no pull request description: [`check-pr`](#check-pr) checks a pull request.

| Option | Effect |
|---|---|
| `--strict` | also fail on warnings |
| `--max-files N` | list up to `N` files for each problem (default 10) |
| `--landed` | check `HEAD` as landed ([above](#options-for-pull-requests-and-branches)) |

**With `[history]`** it checks every line, and also fails on:

- `[[commits]]` and `[[attestations]]` entries that point nowhere;
- a `[[commits]]` entry for a commit inside a pull request, or one that breaks the rules of a declaration;
- an entry of the ignore-revs file that names no commit;
- in a checkout of a branch, a record file that the branch adds with a problem of its findings, report or reviewer. Landed record files are read as they are. Whether a record belongs in the pull request that adds it is for `check-pr`.

Lines that haven't landed fail nothing on their own.

**Warnings,** which only `--strict` fails on: an annotation that matches no file; an attestation of a file under `precedence = "override"`; an ignore-revs entry for a merge; history mode without a git work tree or without git, which falls back to the annotations. **Notes** never fail: what the words of history suggest, such as reverts, commits that look like pull requests, ignore-revs entries for commits that declare levels or look like pull requests, landed messages that name an AI review, which isn't read, and pull requests that landed without a generation or human review level, whose message may be older than their description ([Fix mistakes](fixing.md#the-merge-box-held-an-older-description)).

## check-pr

```bash
aisignoff check-pr --base "$BASE_SHA" --landing-branch main --topic "$TOPIC_SHA" \
  --declare-from description.md --author jane
```

Checks one committed proposal and prints one JSON object with two results ([The check before the merge](pull-requests.md)):

- **Candidate** checks the proposal: its files, declarations and records, by its own configuration and gate.
- **Protection** says whether it changes a protected setting ([Protection](protection.md)).

Each has an integer `status`: `0` passes or doesn't apply, `1` refuses, `2` couldn't use an input or make the comparison. The exit code is Candidate's, so a protected change can give exit code `0` with Protection `1`. [Contract 6.8](contract.md#68-the-check-of-a-pull-request) has the table of both statuses for every case, and which failure counts first.

| Option | Effect |
|---|---|
| `--base REV` | required: B, the tip of the landing branch as fetched from `origin` (`origin/main`). A local branch counts only where `origin` has no branch of that name |
| `--topic REV` | required: T, the tip of the pull request's branch as the host names it. `HEAD` never stands in for it |
| `--preview-topic REV` | where `HEAD` is a merge preview: the same commit as `--topic`, else both results are `2`. The preview must have exactly the parents B and T, in that order, and T's tree, else Candidate is `1` and Protection `2`. Without this option, `HEAD` must be T |
| `--landing-branch NAME` | the branch the pull request lands on, with or without `refs/heads/` |
| `--declare-from FILE` | required: the pull request description (`-` for standard input), read whole as the message of its merge or squash commit |
| `--author NAME` | required: the pull request's author as the host gives it. The human review of ticked template boxes is by them; a bot names its [responsible person](pull-requests.md) |
| `--protect-path PATH` | repeatable: another protected path, relative to the repository's root. A literal path: no glob, no `.`, `..` or empty segment, no backslash. The trusted caller chooses it, never the proposal |
| `--strict` | Candidate also fails on warnings, as `lint --strict` does |
| `--max-files N` | list up to `N` files for each problem (default 10) |
| `--pr-number N` | record the pull request's number in the result; nothing is checked with it. Below 1 is an unusable input |

**The landing branch** is the one given with `--landing-branch`, else the one that `origin` or the CI's event names, else the `default-branch` in the `SIGNOFF.toml` of B, else `main` or `master`. If `origin` or the event and that setting name branches with different tips, both results are `2`. The proposal's own setting never chooses it.

**Inputs that give both results `2`:** a missing `--base`, `--topic`, `--author` or `--declare-from`; a description that is missing, isn't UTF-8 text or has a NUL byte; a revision that doesn't exist; a `--base` that is `HEAD`, or neither the tip of the landing branch nor an ancestor of it; a name that git finds more than once (a tag and a branch); a shallow clone; the run of a merge queue. Give full hashes or qualified names (`refs/heads/NAME`) in automation. `--landing-branch origin/main` is refused where `origin/main` was fetched: give `main`.

**On GitHub Actions,** a `--topic` that is the checked-out merge preview (`$GITHUB_SHA` of a `pull_request` run) gives both results `2`, since the preview contains the target whether the branch does or not. Pass `github.event.pull_request.head.sha`.

**A stale or dirty proposal,** where T lacks B, B is no longer the tip, the preview doesn't fit, or tracked files differ from `HEAD`, gives Candidate `1` and Protection `2`. Take the target in and check again.

**What a pull request may add to the review folder** is part of Candidate: a change adds only `self` records of its own review, each naming the content it reviewed; a pull request that only adds files to the folder adds reviews of what has landed, and no `self` entry ([contract 4.4.3](contract.md#s4-4-3)).

**An error in the command line itself,** such as an unknown option, a value of the wrong type or a negative `--max-files`, comes before the check: exit code `2`, a message on standard error and no JSON. Treat missing or invalid JSON as a failure of both results.

### Stable keys

In 1.x, only these keys of the object keep their name and meaning ([contract 6.3](contract.md#63-json-output-format-1)):

| Key | Value |
|---|---|
| `candidate.status`, `protection.status` | `0`, `1` or `2`, in every object |
| `protection.applicable` | `true` or `false`, there unless `protection.status` is `2` |
| `base`, `candidate_commit`, `topic` | the full hashes of the compared commits |
| `landing_branch` | the name of the landing branch, without `refs/heads/` |
| `description_sha256` | the SHA-256 digest of the description's bytes |

The last three rows are there whenever `candidate.status` is `0`. At `1` or `2` they may be missing, and `description_sha256` may be `null`. Every other key is a diagnostic that may change in any release: `output`, `changes`, `entries`, `observed`, the `comparison` object, and `candidate.report`, whose shape is not that of `report --json`. A reader ignores keys it doesn't know, and takes a missing object or status as a failure of both checks.

The identifiers help a trusted integration compare its inputs with the host's. They don't prove that the host's refs, the description, the inherited gate or the result are still current.

## protect

```bash
aisignoff protect --base "$BASE_SHA"
```

Compares the protected settings of a trusted target with `HEAD`, without the checks of the proposal ([Protection](protection.md)). It reads no description, and doesn't check that the tree is clean, that `--base` is a tip or an ancestor, or the git version.

| Option | Effect |
|---|---|
| `--base REV` | required: the trusted target commit |
| `--preview-topic REV` | where `HEAD` is a merge preview: the topic, which the preview is checked against (a preview that doesn't fit gives `2`) |
| `--protect-path PATH` | repeatable: another protected path, as for `check-pr` |

Exit code `0`: no protected change, or neither side uses history mode. `1`: a protected change. `2`: no comparison, such as a `--base` that is `HEAD`'s own commit, a name that git finds more than once, or an invalid `GIT_HOST` or `--protect-path`. `protect` decides nothing about whether a change may land.

## report

```bash
aisignoff report --json
aisignoff report --tree --depth 2 --weight lines --files --markdown
aisignoff report --html report.html --title "Source review" --with-source --since origin/main
```

Summaries of the declarations. See [Reports and badges](report.md), which also lists the keys of the JSON output.

| Option | Effect |
|---|---|
| `--files` | one line per file; with `--tree`, every file in the tree; with `--json`, only with `--tree` (`report --json` lists every file anyway) |
| `--json` | machine-readable, with `format` and `aisignoff` |
| `--tree` | the level mix of each folder |
| `--depth N` | with `--tree`: folders down to depth `N` |
| `--weight files` or `--weight lines` | with `--tree`: what the shares count (default `files`) |
| `--markdown` | with `--tree`: a Markdown table, for a CI job summary |
| `--html PATH` | write the interactive folder report, one HTML file |
| `--title TITLE` | with `--html`: the page title (default: the repository's or folder's name) |
| `--with-source` | with `--html`: embed each file's text, for the view by line |
| `--since BASE` | with `--html`: mark the lines changed since `BASE` |
| `--landed` | check `HEAD` as landed ([above](#options-for-pull-requests-and-branches)) |

`--html` can be combined with `--tree`. `--json` with `--html` needs `--tree`, since the HTML file is no JSON. An option used without the one it needs is a usage error.

## diff

```bash
aisignoff diff origin/main --depth 2 --json
aisignoff diff origin/main --files --declare-from description.md --author jane
aisignoff diff origin/main -g G0 -H H1 --reviewed-by "Jane Doe"
```

The levels of the lines changed between the merge base of `BASE` and `HEAD`, and the working tree. It estimates: it reads files, record files and reports that aren't committed yet, and doesn't run the checks of a pull request, which [`check-pr`](#check-pr) runs on committed inputs. See [The lines of a change](report.md#the-lines-of-a-change-aisignoff-diff).

| Option | Effect |
|---|---|
| `BASE` | required: the commit, branch or tag to compare with, such as `origin/main` |
| `--depth N` | group by folders down to depth `N` (default 1) |
| `--files` | one row per file instead; not with `--depth` |
| `--markdown` | a Markdown table, for a CI job summary |
| `--json` | machine-readable, with `format` and `aisignoff` |
| `-g`, `-H` and their names | declare the change, generation and human review only |
| `--declare-from FILE`, `--author NAME` | declare the change from its description ([above](#options-for-pull-requests-and-branches)) |

A declaration of the change applies to the changed lines that carry no declaration of their own yet. It doesn't apply to a change that doesn't go into the default branch, or to files under `precedence = "override"`. With `[history]`, a changed line's AI review is that of the record files; without it, that of the file's annotation.

## attest

```bash
aisignoff attest src/solver.py -H H2 --reviewed-by "Jane Doe"
aisignoff attest src/solver.py -a A1 --findings none --ai-reviewed-by "Independent reviewer" --at HEAD~1
aisignoff attest src/solver.py --commit HEAD~1 -a A1 --findings major --ai-reviewed-by "Independent reviewer"
aisignoff attest --self -a A1 --findings none --finding minor=src/solver.py \
  --ai-reviewed-by "Independent reviewer" --to reviews/solver.toml
aisignoff attest --self -a A2 --findings none --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high]" \
  --report reviews/pull14.md --to reviews/pull14.toml
```

Records one review level with the names it needs: a person's review (`-H` with `--reviewed-by`), or an AI review (`-a` with `--ai-reviewed-by`). Give the two in two calls. Needs `[history]`: without it, `attest` is refused (exit code `2`). [Record a review](record-a-review.md) has the steps, and [Reviews](reviews.md) what a review covers.

| Option | Effect |
|---|---|
| `PATHS` | files or folders; a folder means every declared file below it |
| `-H LEVEL`, `--reviewed-by PERSON` | a person's review, appended to `SIGNOFF.toml` |
| `-a LEVEL`, `--ai-reviewed-by MODEL` | an AI review of A1 to A3, written to a new record file of the review folder. `--ai-reviewed-by` names the reviewing models only: a path or link there is refused |
| `--findings SEVERITY` | required with `-a`: the findings of every file that no `--finding` names |
| `--finding SEVERITY=PATH` | with `-a`, repeatable: the findings of one file |
| `--report PATH` or `--report URL` | the report of the AI review, required for A2 and A3: the path of a file from the project root as git tracks it, which you commit with the record, or an `http` or `https` link with a host |
| `--at REV` | record the files' content as it was at `REV` |
| `--commit REV` | record a review of the lines that `REV` landed, instead of whole files |
| `--self` | record the AI review of the change on this branch, before the merge ([below](#attest-self)) |
| `--to FILE` | for `-a`: the new record file, directly in the review folder and not ignored by git. Default `reviews/<date>-<commit or file>.toml`, with the UTC date of the run, numbered if that exists; the name isn't covered by the contract |

**What an entry names.** Without `--commit`, `attest` writes one `[[attestations]]` entry per file with its `path` and the git blob hash of its content (`blob`). With `--at REV`, the content is that at `REV` and the path the file's name at recording; a historical path it can't establish, or a content that its file's first-parent history never had, stops it (exit code `2`). With `--commit REV`, the entry names the commit by its full hash: `REV` is a commit of the default branch's first-parent history (a pull request's merge or squash commit), given as anything git resolves. Paths given with `--commit` are named as the commit had them; a folder means the files the commit changed below it; without paths, all of them.

**`--finding`.** `PATH` is one file, written as the entry's `path` is, from the project root. With files or `--self`, a `PATH` that this call doesn't record is refused. With `--commit`, `--finding` makes one entry per file that the commit changed and still has, each with `commit` and the file's `path` in that commit. A file deleted since, or one that needs no declaration now, gets no entry, and the output names it. The same `PATH` twice, a severity that isn't one of the five, a missing `=`, and `--finding` without `-a` are usage errors (exit code `2`). The output lists the files whose findings differ from `--findings`.

**Refused:** `-a A0`; `-a` together with `-H`; files under `precedence = "override"`; `-a` where `[review] dir = ""` leaves no place for an AI review; a `--to` file that exists. `-g` and `--assisted-by` aren't options of `attest`: a generation is corrected with [`correct`](#correct).

### attest --self

`--self` records the AI review of the change on this branch, before it lands. It goes without `--at`, `--commit` and `-H`.

- **One entry per file:** `commit = "self"` with the file's `path` and its `blob` at `HEAD`, the content that was reviewed. Once landed, it covers the lines that the change's merge or squash commit lands in that file.
- **Which files.** Without paths, every file that the change changes outside the review folder: those that differ between the merge base of `HEAD` with the default branch and `HEAD`, and that `HEAD` has (not a submodule). Files under `precedence = "override"` are left out and named. With paths, those of them that are named; a named path that the change doesn't change is refused (exit code `2`).
- **Committed content.** A file to record whose content in the work tree or the index differs from `HEAD`, or a named file that isn't committed, is refused: commit first.
- **Stale entries.** From the record files that the branch adds, it removes every `self` entry that reviews nothing of the change any more, also another reviewer's: one that names another content of a file it records, and one of a file the change no longer has or no longer changes. A record file left without entries is deleted. Where an entry can't be taken out without changing another one, it writes nothing, names the file and exits `2`: remove the entry by hand.
- **A moved or reconfigured review folder** on the branch is refused (exit code `1`), and its record files stay as they are. Land the move on its own first.

It prints the number of files it recorded, their names (at most ten, and how many more) and what it removed. Commit the record file with the report. The gate judges the reviewer for each file the entry names ([The gate](gate.md)).

## correct

```bash
aisignoff correct HEAD~1 -g G0 -H H1 --reviewed-by "Jane Doe"
```

Appends a `[[commits]]` entry to `SIGNOFF.toml`: a person's correction of the declaration of the commit `REV`, axis by axis ([Fix mistakes](fixing.md)). The entry stores the commit's full hash. Needs `[history]` (exit code `2` without it).

| Option | Effect |
|---|---|
| `REV` | required: the commit that landed the lines, a pull request's merge or squash commit or a commit made on the default branch directly |
| `-g`, `-H` and their names | the axes to correct, at least one |

It corrects generation and human review only. A commit's own AI review is A0; an AI review of its lines is recorded with `attest --commit REV -a …`. A commit that isn't on the first-parent history of `HEAD`, such as one inside a pull request, is refused, since it declares nothing. The entry is checked together with the commit's message and its earlier entries.

## gc

```bash
aisignoff gc --dry-run
```

Deletes the records that cover no line any more: `[[attestations]]` and `[[commits]]` entries of `SIGNOFF.toml`, and record files of the review folder none of whose entries covers a line. Deleting them changes no level, and git's history keeps them. Needs `[history]`.

| Option | Effect |
|---|---|
| `--dry-run` | only list them |

- **What covers no line.** An entry whose file sequence ended, whose reviewed lines have all changed since, or whose commit owns no line of a declared file any more. A record of excluded content, or a commit that still owns an excluded line, stays for when the exclusion is lifted. A record file with one entry that still covers a line stays whole.
- **When it stops.** While `lint` reports a problem with the records, and at a person's review of a content that several file sequences match, which a maintainer repairs by hand. Where the entries of `SIGNOFF.toml` aren't written as `[[attestations]]` or `[[commits]]` tables (an inline array), or deleting them would change another setting or entry, it deletes nothing and exits `2`.
- **What it leaves.** A table ends at the next header, and comment lines right above that header stay with it. Every line outside the deleted tables stays as it is, blank lines too.

Run it on an up-to-date default branch, and land the result in a pull request: the check before the merge lets a change delete a record file that covers no line. List a reformatting commit in the ignore-revs file before you run it: until then, the commit owns the lines it touched, and their records cover none.

## badge

```bash
aisignoff badge --out badges --weight lines --landed
aisignoff badge --commits --out badges --markdown
```

Writes badge files in the [shields.io endpoint](https://shields.io/badges/endpoint-badge) schema, as UTF-8. See [Badges](report.md#badges).

| Option | Effect |
|---|---|
| `--out DIR` | the folder to write to (default `badges`), relative to the current directory, not to `--root` |
| `--weight files` or `--weight lines` | for the badges by files: what the shares count (default `files`). It doesn't apply to `--commits` |
| `--landed` | check `HEAD` as landed ([above](#options-for-pull-requests-and-branches)); not with `--commits` |
| `--commits` | count changes instead of files |
| `--markdown` | with `--commits`: print a summary for a CI job summary |

**By files** it writes `aisignoff-generation.json`, `aisignoff-human-review.json`, `aisignoff-ai-review.json` and `aisignoff-findings.json`. An axis that fails counts as undeclared. In static mode the labels end in ` (static)`.

**With `--commits`** it writes `ai-generation.json`, `ai-human-review.json` and `ai-review.json`, and needs no `SIGNOFF.toml`. It counts the declaration of each commit on `HEAD`'s first-parent history (a merged pull request's merge or squash commit), read from its message as `check-pr` reads a description. It skips commits without a generation level. A human review that a commit leaves out, an axis that breaks a rule of a declaration, an invalid level and conflicting levels count as `unknown`. Whether a reviewer is a self-check is judged before the merge only, never here.

- **The AI review of a change** is its [whole-change level](levels.md#ai-review-a0-to-a3), from the original `self` entries that its commit added to the review folder active then, even if they were moved, repaired or deleted later. Without `[history]`, every change counts as A0.
- **Today's settings apply:** the `[[commits]]` corrections, `ai-reviews-since`, the exclusions and overrides, and the blame settings.
- **It stops** (exit code `2`) in a shallow clone, and with `[history]`, before it writes a badge, on an ignore-revs file that `lint` refuses.

## guide

```bash
aisignoff guide --role dev       # the agent that writes the change and declares it
aisignoff guide --role review    # the independent AI reviewer
aisignoff guide --role dev --base origin/release  # brief another local target
aisignoff guide --agents-md      # point AGENTS.md (and an existing CLAUDE.md) at the two commands
aisignoff guide --skills         # write both guides into the repository's .claude/skills
```

Prints a briefing of the repository, followed by the instructions for the role. See [Work with AI agents](agents.md).

| Option | Effect |
|---|---|
| `--role dev` | the agent that writes a change: generation, model and effort, where the declaration goes. It leaves the human review to the person and the AI review to an independent reviewer, and ends with [`pr-body`](#pr-body) |
| `--role review` | the independent AI reviewer: how to review, the severities, how to report and record findings |
| `--base REV` | with `--role`: brief this local commit as the target. An invalid revision exits `2` |
| `--agents-md` | insert or update the pointer between `<!-- aisignoff:begin -->` and `<!-- aisignoff:end -->` in `AGENTS.md` (created if missing) and an existing `CLAUDE.md` |
| `--skills [DIR]` | write `aisignoff-dev/SKILL.md` and `aisignoff-review/SKILL.md` into `DIR`, relative to the current directory (default `.claude/skills` of `--root`) |

**The briefing** names the target ref and commit, chosen as `check-pr` chooses the landing branch: the branch that `origin` or the CI event names, else the one that the committed `SIGNOFF.toml` of `main` or `master` names, else `main` or `master`. `origin/main` comes before a local `main`, also one that is ahead. The checkout's own setting counts only where neither branch exists. From the target's commit it reports the mode, the review folder, `exclude` and the [effective gate](gate.md) with its sources, also where the working copy's `SIGNOFF.toml` is missing or doesn't load; it notes where the working copy differs. Where the target is unknown, it says so and marks the settings of the working tree as a preview: pass `--base`. Local refs can be behind CI.

**The version pin.** The briefing compares the installed version with the Actions variable that declares the CI pin ([The version pin](ci.md#the-version-pin)). A mismatch warns, and the command still exits `0`.

**Skills** point to the live guide and hold a labelled copy of the guide of the release that wrote them, for offline use. Rerun `aisignoff guide --skills` to refresh them.

## pr-body

```bash
aisignoff pr-body                    # the template GitHub would use for a pull request from here
aisignoff pr-body --template bugfix  # one of a PULL_REQUEST_TEMPLATE folder
aisignoff pr-body --offline          # only the repository's own template
aisignoff pr-body --responsible alice  # opened by a bot: alice answers for it
aisignoff pr-body --model "<model name and version>" --effort "<effort>"
aisignoff pr-body > description.md && gh pr create --body-file description.md
```

Prints the pull request template to fill in, on standard output, and says on standard error where it came from. GitHub fills a template into the description only in its web form: `gh pr create --body`, `--body-file` and the REST API start from an empty description.

| Option | Effect |
|---|---|
| `--template NAME` | one template of a `PULL_REQUEST_TEMPLATE/` folder, by file name, with or without `.md` |
| `--remote NAME` | the git remote whose URL names the owner (default `origin`, else the first remote) |
| `--offline` | don't ask GitHub for the owner's default template, or who `gh` is signed in as |
| `--responsible LOGIN` | the pull request is opened by a bot: add `Responsible person: @LOGIN` (with or without `@`; a bot's login is refused) |
| `--bot` | the pull request is opened by a bot: add the line with the placeholder `@<human login>`, which fails the check until it is replaced |
| `--model NAME` | repeatable: tick the box of a model that wrote the change, as the gate's ranking names it |
| `--effort EFFORT` | the effort of `--model` (default `$AISIGNOFF_EFFORT`, else `$CLAUDE_EFFORT`) |

**Where it looks,** in GitHub's order:

1. The repository's own template: `pull_request_template.md`, in any case, in `.github/`, the root or `docs/`, or a `PULL_REQUEST_TEMPLATE/` folder there. A folder's only template is taken; of several, `--template` picks one.
2. Only where the repository has none: the owner's default, in the same places of the owner's `.github` repository. It asks GitHub's API with `gh` where that is installed and signed in, otherwise directly, with `GH_TOKEN` or `GITHUB_TOKEN` if set.

Where neither has a template, or the owner's can't be read, it prints a short description with empty `AI-Generation:`, `Human-Review:`, `Reviewed-by:` and `Assisted-by:` lines, says why, and exits `0`. It exits `2` where a folder has several templates and none is named, or the named one doesn't exist.

**The responsible person.** A pull request opened by a bot (a login ending in `[bot]`, or a GitHub App's token such as a workflow's `GITHUB_TOKEN`) names the person who answers for it ([The check before the merge](pull-requests.md)). `pr-body` adds the line below the template's comment that asks for it, else at the end, never inside a code block, and not where the text has one. Without `--responsible` and `--bot`, it asks `gh` who it is signed in as (not with `--offline`) and adds the placeholder line for a bot or a GitHub App. Where the template never closes a code block or a comment, the check couldn't read the line: it prints nothing and exits `2`.

**`--model`.** A box takes the names its entry of the [ranking](gate.md#naming-a-model) would take: a box `**Claude Opus 5**` takes `Claude Opus 5.5`, and the declaration keeps `5.5`; a name without a version ticks only a box without one. Give the version that wrote the change. The effort comes from `--effort`, the environment, or the name itself (`"Gemini 3 (Google) [effort=pro]"`). A model without a box, or a second model whose box is taken, goes into the box **Other:**, or into the `Assisted-by` line of the fallback. Where the template has boxes for the same model of several vendors, a name without its vendor is a usage error. Only the boxes that the check reads are ticked: those between the last G box and the first H box, outside comments and code. It prints nothing and exits `2` where the template has no place that names each model, and where it has G boxes and also fills in an `AI-Generation:` or `Assisted-by:` line. Blank key lines next to the boxes are fine.

## template

```bash
aisignoff template                                    # print it
aisignoff template --out .github/PULL_REQUEST_TEMPLATE.md
```

Writes AIsignoff's pull request template with one model box per model of the [gate's ranking](gate.md#the-ranking), such as `- [ ] **Claude Opus 6** (Anthropic) [effort=]`, and a comment that lists the efforts each allows.

| Option | Effect |
|---|---|
| `--out FILE` | write it to `FILE` instead of standard output |

It needs an effective gate: `.github/aisignoff-gate.toml`, or the organisation's default; without one it stops with exit code `2`. The template has a model box for each model of its ranking, and none where the gate has no `[[model]]`. Run it in the organisation's `.github` repository, whose template is every repository's default, after a change of the ranking.
