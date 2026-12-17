# Command reference

```bash
aisignoff --root . lint
```

| Command | What it does |
|---|---|
| [`init`](#init) | create `SIGNOFF.toml` |
| [`annotate`](#annotate) | declare files in `SIGNOFF.toml` |
| [`lint`](#lint) | check that the files have a valid declaration |
| [`check-pr`](#check-pr) | evaluate candidate and protected changes as separate results |
| [`protect`](#protect) | compare protected changes against a trusted target |
| [`report`](#report) | summaries, the folder tree and the interactive report |
| [`diff`](#diff) | the levels of the lines changed since a commit |
| [`attest`](#attest) | raise the reviews of whole files, of the lines of a commit, or of the change on this branch (`[history]`) |
| [`correct`](#correct) | correct the declaration of a commit (`[history]`) |
| [`gc`](#gc) | delete the records that cover no line any more (`[history]`) |
| [`badge`](#badge) | write shields.io badge files |
| [`guide`](#guide) | the brief for an AI agent that writes or reviews a change |
| [`pr-body`](#pr-body) | print the pull request template to fill in |
| [`template`](#template) | write the pull request template with the model boxes of the gate's ranking |

**Global options** go before the command: `--root DIR` runs on another directory (default `.`), `--version` prints the version. Options are given by their full names (`--declare-from`, not `--decl`): an abbreviation is a usage error (exit code `2`). The short forms are `-g`, `-H` and `-a`, and `--option=value` works. A name or other text that the locale can't decode is refused (exit code `2`): set a UTF-8 locale such as `LC_ALL=C.UTF-8`.

**Exit codes:**

| Code | Meaning |
|---|---|
| `0` | the command did what was asked; for `lint`, at least one file was checked and nothing blocks. Lines that haven't landed can still lack a declaration |
| `1` | `lint` or `check-pr` found a candidate problem, an invalid gate file of the repository included, `protect` found a protected change, `attest --self` refused a review-folder reconfiguration, or `gc` can't delete entries of `SIGNOFF.toml` without changing others |
| `2` | the command couldn't run: a usage error, an inherited gate that can't be reached or used, an invalid or unreadable `SIGNOFF.toml` or record file, a setting that names nothing (`default-branch`, except with `--landed`, which doesn't look it up, `ignore-revs-file`, `require-trailers-since`, `ai-reviews-since`), a file that can't be read or written, git missing or older than 2.34 where history is read, a `HEAD` that git can't read |
| `3` | an internal error: a bug in aisignoff, reported with a traceback |

## Level options

`init`, `annotate`, `correct`, `attest` and `diff` take a declaration as options:

| Option | Value | Taken by |
|---|---|---|
| `-g`, `--generation` | G0–G3 | `init`, `annotate`, `correct`, `diff` |
| `-H`, `--human` | H0–H3 | `init`, `annotate`, `correct`, `attest`, `diff` |
| `-a`, `--ai` | A0–A3 | `attest`; `init` and `annotate` without `[history]` |
| `--assisted-by TOOL` | the AI that wrote it (G1–G3); repeatable | as `-g` |
| `--reviewed-by PERSON` | the responsible human; repeatable | as `-H` |
| `--ai-reviewed-by MODEL` | the AI that reviewed it, and how (A1–A3); repeatable | as `-a` |
| `--report PATH` or `--report URL` | the report of an AI review (required for A2 and A3): its path from the project root, as git tracks it, or an `http` or `https` link with a host | `attest` |
| `--findings SEVERITY` | what an AI review of A1–A3 found | `attest`; `init` and `annotate` without `[history]` |

`diff` takes generation and human review only: a change's AI review is recorded in a record file, and without `[history]` the level options leave a changed line's AI review to its annotation. With `[history]`, the commands that write `SIGNOFF.toml` (`init`, `annotate`, `correct`) refuse an AI review: `SIGNOFF.toml` never declares one, and its AI review is A0 ([Who writes what](signoff-toml.md#who-writes-what)); `attest -a` records an AI review in a file of the review folder. Without `[history]` ([static mode](signoff-toml.md#two-modes)), `init` and `annotate` take `-a`, `--ai-reviewed-by` and `--findings`, and write A0 without them; `attest` and `correct` are refused.

## Options for pull requests and branches

[`check-pr`](#check-pr) checks a pull request, and has its options in its own section. These are for the other commands. See [Lines that haven't landed yet](history.md#lines-that-havent-landed-yet).

| Option | Taken by | Effect |
|---|---|---|
| `--declare-from FILE` | `diff` | declare the change that hasn't landed from its pull request description (`-`: standard input), read as its merge or squash commit's message will be |
| `--author NAME` | `diff` | with `--declare-from`: who the human review of a ticked template is by |
| `--landed` | `lint`, `report`, `badge` | check `HEAD` as a commit of the default branch, taking its first-parent history as the default branch's: for a merge queue's commit (recognised by itself on GitHub Actions) or a release built from the default branch |

## init

```bash
aisignoff init -g G0 -H H1 --reviewed-by "Jane Doe" --history
```

Creates a commented `SIGNOFF.toml`. With `-g` and `-H` (both or neither), it adds a default annotation for `**`, whose AI review is A0 (written as `AI-Review = "A0"` without `--history`; without it, `-a` with its names and findings declares another, as for `annotate`); without them, a commented example. `--history` turns on `[history]` ([Line-level declarations](history.md)); without it, the file has no `[history]` table. Refuses if `SIGNOFF.toml` exists.

With `--history`, it also writes `.github/aisignoff-gate.toml`, unless the file exists. When an organisation default exists or cannot be read, its example catch-all rules are commented out so they do not replace inherited rules; otherwise the required `[[develop]]` and `[[review]]` rules for `**` are active.

With or without `--history`, it adds a short section to `AGENTS.md` (created if missing, and to `CLAUDE.md` if that exists) that tells AI agents to run [`aisignoff guide`](#guide) before they commit or review. `--no-agents-md` leaves both files alone, in both modes.

A workflow that sets up a repository runs `aisignoff init --history`: without `-g` and `-H`, the `**` annotation is a commented example that a person fills in. Once the files have landed, `lint` fails until it is filled in, unless their commits declare them. Before that, as in a repository without a commit, `lint` only notes lines that aren't declared yet.

## annotate

```bash
aisignoff annotate src/ -g G0 -H H1 --reviewed-by "Jane Doe"
```

Appends one annotation for all `PATHS` (files, folders or quoted globs). `-g` and `-H` are required. With `[history]`, the AI review of an annotation is A0 and is never written (`-a` is refused), and the declaration must meet the [gate's](gate.md) minimum levels. Without it, `-a` (with its names and findings) declares the AI review, A0 by default. The declaration must be complete. See [Declaring files](files.md#annotations).

## lint

```bash
aisignoff lint --strict --max-files 20
aisignoff lint --landed
```

Fails if any file lacks a valid declaration, or if no files were found. It reads no pull request description: [`check-pr`](#check-pr) checks a pull request. Problems are grouped, with up to `N` files listed for each (default 10). With `[history]`, it checks every line, and also fails on `[[commits]]` and `[[attestations]]` entries that point nowhere, `[[commits]]` entries for a commit inside a pull request, `[[commits]]` entries that break the built-in rules (and new ones below the gate's rules), and entries in `.git-blame-ignore-revs` that aren't commits. Lines that haven't landed fail nothing on their own. In a checkout of a branch, `lint` also judges the record files that the branch adds: their findings, their report and their reviewer. Landed ones are read as they are. Whether a record belongs into the pull request that adds it is for [`check-pr`](#check-pr).

`--strict` also fails on warnings: annotations that match no file; attestations of files under `precedence = "override"`; an ignore-revs file that lists a commit that declares levels or is a merge; history mode without a git work tree (or without git), which falls back to the annotations. What the words of history suggest (reverts, commits that look like pull requests, landed messages that name an AI review, which isn't read) is a note, which `--strict` doesn't fail on.

## check-pr

```bash
aisignoff check-pr --base "$BASE_SHA" --landing-branch main --topic "$TOPIC_SHA" \
  --declare-from description.md --author jane
```

Evaluate one committed proposal and print a JSON object with `candidate` and `protection` results.
Each has an integer `status` and text `output`: `0` is success or not applicable, `1` is a refusal,
and `2` means required inputs or the comparison could not be used. The command's own exit status
is Candidate's; a definite protected change can therefore give Candidate `0` and Protection `1`.
An incomplete shared comparison cannot give Candidate `0`. A stale or dirty proposal gives
Candidate `1` and Protection `2`; missing or unusable inputs give both results `2`. The revisions, the
remote and the description are read before a stale or dirty proposal is refused, so a missing one gives `2`
there too. A description that is missing, isn't UTF-8 text or has a NUL byte is such an input on every comparison; the message names
the file given, or standard input. One that can be read and declares too little fails Candidate alone (`1`).
Candidate also decides which records the proposal may add: a change adds only `self` records of its own
review, each of the content it lands, and a pull request that only adds files to the review folder adds no `self` entries, only reviews of what has landed
([contract 4.4.3](contract.md#s4-4-3)). [`protect`](#protect) reads no description. An error in the command line itself, such as an unknown option or a negative
`--max-files`, comes before the check: exit code `2`, a message on standard error and no JSON. Treat missing or invalid
JSON as a failure of both results. A `--pr-number` below 1 does give JSON, with both results `2`.
An invalid `GIT_HOST` or `--protect-path` concerns Protection only. Protection
also includes `applicable`, the changed `changes` paths, and `entries` with each path's before and
after Git mode and object ID when those entries can be compared. Its `incomplete` flag is `true`
when a changed, unreadable candidate `SIGNOFF.toml` follows a history-mode target: the file itself
is a known protected change, but candidate-dependent protected paths cannot all be discovered.
Protection then returns `1`, and Candidate returns `2`; waiving the known protected change must
not be treated as validation of the unknown comparison.

`protection.observed` separately lists known raw differences, including static-mode changes outside
Protection's applicability. Each entry has its path, before and after mode/object ID, operation and
reason; watched subtrees are expanded to changed paths. `complete: false` means candidate-dependent
paths or the diagnostic read could not all be determined. Its notes explain recognized reset and
inheritance effects without printing policy contents. These observations never grant a verdict or
replace `protection.status`; errors may leave the list partial.

On a complete comparison the object records the full `base`, `candidate_commit`, `topic`,
`landing_branch`, `author`, resolved `git_host` and SHA-256 digest `description_sha256` of the
exact description bytes. `protected_paths` lists trusted extra paths, and `inherited_policies`
identifies fetched organisation policies. `comparison.repository` is
`[host, namespace, name]` from the remote, with the full namespace (`group/subgroup` on GitLab), or `null` if
the remote doesn't identify it, such as a proxy URL with a longer path. `comparison` also has the project
root, tree IDs, object format, modes, complete watched paths and tool version. An independently supplied `--pr-number` is recorded there; the caller must verify it and the
repository identity with the host. A completed `candidate.report` contains the pull request declaration,
findings and errors, plus file and repository results from the same evaluation. Early refusals can omit it;
never treat an omitted report as success. The target and topic must be independently fetched. `--landing-branch`
names the independently verified landing branch. Without it, the branch is the one that `origin` or the CI event
names, else the `default-branch` in the `SIGNOFF.toml` of `--base`, else `main` or `master`; if the first two name
branches with different tips, both results are `2`. `--base` must be the tip of that branch as fetched from `origin`
(`origin/main`), and if it is a branch's name, that of this branch: another branch with the same tip gives `2`; a local branch counts only where `origin` has no branch of this name here. `--topic` is required and names the tip of the pull request's
branch; `HEAD` never stands in for it, since a wrong checkout would then be judged as the proposal. When `HEAD` is
another commit, it has to be a two-parent merge preview of the target and that topic with the topic's tree: pass the
same commit as `--preview-topic`, and the check verifies it. Without `--topic`, or with another checkout and no
`--preview-topic`, both results are `2`. On GitHub Actions, a `--topic` that is the checked-out merge preview
(`$GITHUB_SHA` of a `pull_request` run) gives `2` too: pass `github.event.pull_request.head.sha`.
In automation, pass full hashes or qualified names. For a local branch its name is enough, unless a tag has the same
name: a name that git finds more than once in `--base`, `--topic`, `--preview-topic` or `--landing-branch` gives both
results `2`. Write `refs/heads/NAME` then, also for `--landing-branch`. `--landing-branch origin/main` is refused in the
same way where `origin/main` was fetched: give `main`, or `refs/heads/origin/main` for a branch with that whole name.
Shared-input errors can omit the identifiers. `--author` is required and names the pull request's author as the host
gives it: the human review of ticked template boxes is by them, and a bot has to name its
[responsible person](pull-requests.md#kinds-of-pull-requests). Without it both results are `2`. `--protect-path PATH` can be
repeated for additional trusted, repository-relative literal paths; the proposal must not choose
them. These identifiers help a trusted integration compare its inputs; they do not prove
that the host refs, body, inherited policy or result are still current. See [Protection](protection.md).

| Option | Effect |
|---|---|
| `--strict` | Candidate also fails on warnings, as `lint --strict` does |
| `--max-files N` | list up to `N` files for each problem (default 10) |
| `--pr-number N` | record the pull request's number in the result; nothing is checked with it |

The contract has the [table of both statuses](contract.md#68-the-check-of-a-pull-request) for every kind of failure.

### Stable keys

In 1.x, only these keys of the object keep their name and meaning ([contract 6.3](contract.md#63-json-output-format-1)):

| Key | Value |
|---|---|
| `candidate.status`, `protection.status` | `0`, `1` or `2`, in every object; a [usage error](#check-pr) prints no object |
| `protection.applicable` | `true` or `false`, there unless `protection.status` is `2` |
| `base`, `candidate_commit`, `topic` | the full hashes of the compared commits |
| `landing_branch` | the name of the branch given with `--landing-branch`, without `refs/heads/` |
| `description_sha256` | the digest of the description's bytes |

The last three rows are always there when `candidate.status` is `0`. A refusal or an error can omit them. Every other key
is a diagnostic and may change in any release, also `comparison` and the shape of `candidate.report`.

## protect

```bash
aisignoff protect --base "$BASE_SHA"
```

Inspect protected changes independently of candidate policy and exclusions. Supply the same trusted
committed base to compare with committed `HEAD`. Unlike `check-pr`, it does not require a clean
checkout or verify ancestry or target freshness. A `--base` that is `HEAD`'s own commit exits `2`, since there is
nothing to compare, and so does a name that git finds more than once, such as a tag and a branch. A designated preview can be checked with
`--preview-topic`. A protected change exits `1`, an unusable comparison exits `2`, and no protected
change or a static-to-static comparison exits `0`. The command does not authorize a change or validate its
reviews. `GIT_HOST` chooses the trusted host's repository-level paths; repeat `--protect-path PATH`
for additional trusted paths. See [Protection](protection.md).

## report

```bash
aisignoff report --json
aisignoff report --tree --depth 2 --weight lines --files --markdown
aisignoff report --html report.html --title "Source review" --with-source --since origin/main
```

All forms take [`--landed`](#options-for-pull-requests-and-branches), and `--html` can be combined with `--tree`. `--json` with `--html` needs `--tree` (the HTML file is no JSON), `--files` with `--json` needs `--tree` (`report --json` lists every file), `--weight` needs `--tree`, and `--title` needs `--html`; otherwise they are usage errors. See [Reports](report.md).

| Option | Effect |
|---|---|
| `--files` | one line per file (with `--tree`: every file in the tree); with `--json`, only with `--tree` |
| `--json` | machine-readable, with `format` and `aisignoff` |
| `--tree` | the level mix of each folder |
| `--depth N` | with `--tree`: folders down to depth `N` |
| `--weight files\|lines` | with `--tree`: what the shares count (default `files`) |
| `--markdown` | with `--tree`: a Markdown table |
| `--html PATH` | write the interactive folder report |
| `--title TITLE` | with `--html`: the page title |
| `--with-source` | with `--html`: embed each file's text for the line view |
| `--since BASE` | with `--html`: mark what changed since `BASE` |

## diff

```bash
aisignoff diff origin/main --depth 2 --json
aisignoff diff origin/main --files --declare-from description.md --author jane
aisignoff diff origin/main -g G0 -H H1 --reviewed-by "Jane Doe"
```

The levels of the lines changed between the merge base of `BASE` and `HEAD`, and the working tree. `--declare-from` or the level options declare the change; they aren't applied to a change that doesn't go into the default branch, or to files under `precedence = "override"`. `--depth N` groups by folders down to depth `N` (default 1), `--files` gives one row per file; the two together are a usage error. The level options declare generation and human review only: with `[history]`, the change's AI review is that of its record files; without it, they leave a changed line's AI review to its annotation. `diff --declare-from` estimates from the working tree: it reads record files and reports that aren't committed yet, and doesn't run the checks of a pull request (the committed records, the content a `self` entry names, the gate): [`check-pr`](#check-pr) does that on committed inputs. See [The lines of a change](report.md#the-lines-of-a-change-aisignoff-diff).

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

Writes one `[[attestations]]` entry per file, with the git blob hash of its content; a folder means every declared file below it. Give one review level with the names it needs: `-H` with `--reviewed-by` (a person's review), or `-a` with `--ai-reviewed-by` (an AI review). `--report` gives [the report](reviews.md#the-report-of-a-review) of an AI review, which A2 and A3 require: a link, or the path of a file from the project root, which you may write after the record and commit with it. `--ai-reviewed-by` names the reviewing models only, and a path or link there is refused. An AI review of A1, A2 or A3 also gives `--findings` (`none`, `trivial`, `minor`, `major` or `critical`), which sets the [findings level](levels.md#findings-f0-to-f3) of every line of the file. `--finding SEVERITY=PATH` (repeatable, AI reviews only) gives one file its own findings; `--findings` stays the findings of every file no `--finding` names. `PATH` is one file, written as the entry's `path` is (relative to the project root). With `--self` and with files given without `--commit`, the entries are per file already, and a `PATH` this call doesn't record is refused. With `--commit`, `--finding` writes one entry per file the commit changed against its first parent and that exists in it (or per file given), each with `commit` and the file's origin `path` in that commit, and none without a path, which would cover the same lines again. Such a file that was deleted since, or needs no declaration now, gets no entry, and the output names it. `PATH` is the file's name in the commit, as the paths given with `--commit` are: a path that names no file the commit changed is refused, and when it is the name now of a file the commit had under another name, the message names that name. The output names where such a file is now. The same `PATH` twice, a severity that isn't one of the five, a missing `=`, and `--finding` without `-a` or with `-H` are usage errors (exit code `2`). The output lists the files whose findings differ from `--findings`. `-a A0` is refused (`-g` and `--assisted-by` aren't options of `attest`), and so are files under `precedence = "override"`. `--at REV` selects the files' bytes at `REV` and stores their paths at recording. A historical path the writer cannot establish, or bytes with no matching snapshot in the file's first-parent sequence or current file, cause exit code `2`. `--commit REV` attests only the lines that commit of the default branch landed (a pull request's merge or squash commit), in the files given (named as the commit had them, a folder meaning the files the commit changed below it) or, without any, in all of them. `REV` takes whatever git resolves (an abbreviated hash, a branch, `HEAD~2`), as with `--at`; the entry stores the commit's full hash. In history, an entry with `commit` and `path` whose `path` names no file the commit changed, by its name there, is an error of `lint` (a record that 0.43 or 0.44 wrote with a file's later name, [To 0.46](migrating.md#to-046)). `--self` records the AI review of the change on this branch before it lands, as the next paragraph says; it goes without `--at`, `--commit` and `-H`. A person's review (`-H`) is appended to `SIGNOFF.toml`. An AI review (`-a`) goes into a new record file of the [review folder](reviews.md#the-review-folder), `reviews/<date>-<commit or file>.toml` (numbered if that exists), or the one `--to FILE` names (directly in the review folder, and not one that git ignores), never into a file that exists, and never into `SIGNOFF.toml`: `-a` with `-H` is refused; attest the two in two calls. With `[review] dir = ""` there is no place for an AI review, and `-a` is refused.

`--self` writes one entry per file, `commit = "self"` with the file's `path` and its `blob` at `HEAD`, the content that was reviewed; each covers the lines that the commit that lands the change (its merge or squash commit) lands in that file. Without paths, it records every file that the change changes outside the review folder: those that differ between the merge base of `HEAD` with the default branch and `HEAD`, and that `HEAD` has (not a submodule), except files under `precedence = "override"`, which it leaves out and names (the override declares them A0, and the gate's `min-ai` doesn't apply to them). With paths, it records those of them that are named, a folder meaning those below it; a named path that the change doesn't change is refused (exit code `2`). It works on commits: a file it would record whose content in the work tree or the index differs from `HEAD`, or a named file that isn't committed, is refused, and it says to commit first; other uncommitted files don't matter. From the record files that the branch adds (those the merge base doesn't have), it removes every `self` entry that reviews nothing of the change any more, also another reviewer's: one of a file it records now that names another content (a state that is gone), and one of a file the change no longer has or no longer changes (renamed, deleted, or changed back), whatever files it records. A record file left without entries is deleted; entries that still match stay. If an entry can't be taken out of a file without changing another one (an entry that isn't written as an `[[attestations]]` table, or a string over several lines that looks like one), it writes nothing and names the file (exit code `2`): remove the entry by hand. It prints the number of files it recorded and their names (at most ten, and how many more), and what it removed. Commit the record file, and the files it changed, with the report ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)). The gate's rules judge its reviewer for each file it records. A pull request may record several reviews, also of the same files ([Several reviews](reviews.md#the-review-folder)). Needs `[history]`: without it, `attest` is refused (exit code `2`). See [Raising a review](reviews.md#what-a-review-covers).

`attest --self` refuses a branch that reconfigures or moves the review folder (exit code `1`). Land the maintenance on its own. Files present at the branch start are kept untouched.

## correct

```bash
aisignoff correct HEAD~1 -g G0 -H H1 --reviewed-by "Jane Doe"
```

Appends a `[[commits]]` entry for the commit `REV` (whatever git resolves; the entry stores its full hash) to `SIGNOFF.toml` ([Correcting a commit](history.md#correcting-a-commit)): a person's correction of its declaration, axis by axis, checked with the commit's message and its earlier entries. It corrects generation and human review only, never the commit's AI review: an AI review is recorded in a record file of the review folder (`attest --commit REV -a …`), and a commit's own AI review is A0. `REV` is the commit that landed the lines: a pull request's merge or squash commit, or a commit made on the default branch directly. With `[history]`, a commit that isn't on the first-parent history of `HEAD` (a commit inside a pull request) is refused, since it declares nothing. Needs `[history]`: without it, `correct` is refused (exit code `2`).

## gc

```bash
aisignoff gc --dry-run
```

Deletes the records that cover no line any more: the `[[attestations]]` and `[[commits]]` entries of `SIGNOFF.toml`, and the record files of the review folder all of whose entries cover none. An entry covers no line when its file was deleted, every line of the content it checked has changed since, or its commit owns and wrote no line of a declared file any more. A record of excluded content or a commit still owning an excluded line stays for when the exclusion is lifted. An ambiguous human content review blocks `gc` and needs manual repair. Deleting them changes no level, and git history keeps them. A record file with one entry that still covers a line stays as it is. `--dry-run` only lists them. Run it on an up-to-date default branch, and land the result in a pull request: the check before the merge lets a change delete a record file of the review folder that covers no line. Needs `[history]` and fails while `lint` reports a problem with the records. Entries of `SIGNOFF.toml` that aren't written as `[[attestations]]` or `[[commits]]` tables (an inline array) can't be told apart by line: `gc` then deletes none and says so (exit code `2`). A table ends at the next header, and comment lines right above that header stay with it. Every line outside the deleted tables stays as it is, blank lines too. If deleting the tables would change another setting or entry, such as where a string over several lines looks like a table, `gc` deletes nothing and stops with exit code `1`. A reformatting commit owns the lines it touched until it is listed in the ignore-revs file, so the records of those lines cover none in between: list it there before you run `gc`, as `gc` says when it deletes something. See [Records that cover no line](reviews.md#records-that-cover-no-line).

## badge

```bash
aisignoff badge --out badges --weight lines --landed
aisignoff badge --commits --out badges --markdown
```

Writes `aisignoff-generation.json`, `aisignoff-human-review.json`, `aisignoff-ai-review.json` and `aisignoff-findings.json` into `DIR` (default `badges`), as UTF-8. `DIR` is relative to the current directory, not to `--root`. See [Badges](report.md#badges).

With `--commits`, it counts changes instead of files: the declaration of each commit on `HEAD`'s first-parent history (a merged pull request's merge or squash commit), read from its message as the check before the merge reads a pull request description, the ticked boxes of the template or "Key: value" lines. It writes `ai-generation.json`, `ai-human-review.json` and `ai-review.json`, needs no `SIGNOFF.toml`, and skips commits without a generation level (from before the declarations). A human review that a commit leaves out counts as `unknown`. With `[history]`, the AI review is the change's [whole-change level](levels.md#ai-review-a0-to-a3). It uses the original `self` entries from record files added in the review folder active at that commit. Without `[history]`, record files are inactive, so every change counts as A0. An exact folder move carries the recording date and adds no review. Later garbage collection, moving the folder, and in-place repairs leave the original records available to the badge. The current line report uses the records as they are today.

The commit badge applies today's `[[commits]]` corrections and `[history] ai-reviews-since` cutoff. It applies today's exclusion and override patterns to the paths of that commit, outside its historical review folder and `SIGNOFF.toml`. Changed text follows today's blame settings. A pure rename, a mode-only edit or a deletion alone contributes no path. A newly added empty file or one emptied by the commit contributes a unit. Overridden files that land a line or unit count at A0. Either way, commits are counted by the hard rules only, as `lint` reads history: an axis that breaks a hard rule (H2 without `Reviewed-by`), a level that isn't one (`g3`), and an axis with conflicting levels in one message count as `unknown` (the conflict with a warning); the rest counts as declared. The key `AI-Verification` of earlier policies is ignored, as `lint` ignores it: such a commit counts as A0. Whether a reviewer is a self-check or a model that wrote the change is judged before the merge, never here. In a shallow clone it stops with exit code `2`: it would count only the commits at hand. With `[history]`, it also stops, with the same code and before it writes a badge, on an ignore-revs file that `lint` refuses: one that can't be used as a whole, or one with an entry that names no commit. `--markdown` prints a summary for a CI job summary. The organisation's *Signoff-Badges* workflow runs it.

## guide

```bash
aisignoff guide --role dev       # the agent that writes the change and declares it
aisignoff guide --role review    # the independent AI reviewer
aisignoff guide --role dev --base origin/release  # inspect a different local target
aisignoff guide --agents-md      # point AGENTS.md (and an existing CLAUDE.md) at the two commands
aisignoff guide --skills        # write both guides into the repository's .claude/skills
```

Prints a repository briefing followed by the installed version's role instructions. The briefing compares the installed version with the [Actions variable that declares the CI pin](ci.md#the-version-pin). A mismatch warns and exits 0. If the pin is unknown, the briefing gives the reason.

The briefing names the local target ref and commit. It selects the branch and its commit as `check-pr` does, so `origin/main` comes before a local `main`, also one that is ahead: the branch that `origin` or the CI event names, else the one that the committed `SIGNOFF.toml` of `main` or `master` names, else `main` or `master`. The checkout's own setting counts only where neither branch exists, since a topic can change it. Use `--base REV` with either role to select a different local commit. An invalid revision exits 2. The settings come from the selected commit, with or without `--base`, even if the working copy's `SIGNOFF.toml` is missing or doesn't load; the briefing only notes how the working copy differs. Without a local default branch, or where `origin` and the target's setting name different branches or a guess contradicts the checkout's setting, the briefing says that the target is unknown and labels the working-tree settings and gate as a preview. Pass `--base` then. From the selected snapshot it reports whether declarations go in the pull request description or file annotations, the review folder, `exclude` and the [effective gate](gate.md) with its sources. Local refs can be behind CI.

- **dev** covers generation, model and effort, and where the declaration goes. It leaves human signoff to the person and AI review to an independent reviewer. When the change is ready, use [`pr-body`](#pr-body) to get the description to fill in.
- **review** covers independent review, severity and how to report findings. When authorised to record, use the example for the applicable review type. The live guide uses the target's configured review folder in its example.

`--agents-md` inserts or updates a one-paragraph pointer between `<!-- aisignoff:begin -->` and `<!-- aisignoff:end -->` in `AGENTS.md` and an existing `CLAUDE.md`. It tells agents to use the release pinned by CI and run the live guide for their role. Run it once in existing repositories to refresh the pointer.

`--skills` writes `aisignoff-dev/SKILL.md` and `aisignoff-review/SKILL.md` into `.claude/skills` of `--root`, or into `DIR` relative to the current directory. Each skill points to the live guide and includes a labelled snapshot of the generating release for offline use. Rerun `aisignoff guide --skills` to refresh existing snapshots.

## pr-body

```bash
aisignoff pr-body                    # the template GitHub would use for a pull request from here
aisignoff pr-body --template bugfix  # one of a PULL_REQUEST_TEMPLATE folder
aisignoff pr-body --offline          # only the repository's own template
aisignoff pr-body --responsible alice  # opened by a bot: alice reviews it
aisignoff pr-body --model "<model name and version>" --effort "<effort>"
aisignoff pr-body > description.md && gh pr create --body-file description.md
```

GitHub fills a pull request template into the description only in its web form: `gh pr create --body`, `--body-file` and the REST API start from an empty description, so the organisation's template and its AI declaration boxes are missing. `pr-body` prints the template to fill in instead, on standard output, and says on standard error where it came from.

It looks where GitHub does, in GitHub's order:

1. The repository's own template: `pull_request_template.md` (in any case) in `.github/`, the root or `docs/`, or a `PULL_REQUEST_TEMPLATE/` folder there. A folder's only template is taken; of several, `--template NAME` picks one by its file name, with or without `.md`.
2. Only when the repository has none: its owner's default, in the same places of the owner's `.github` repository, where GitHub keeps an organisation's or a user's default templates. The owner comes from the URL of the git remote `origin` (`--remote NAME` for another; without `origin`, the first remote), so a fork reads its own owner's. It asks GitHub's API with `gh` where that is installed and signed in, so a private `.github` repository and GitHub Enterprise work, and otherwise directly, with `GH_TOKEN` or `GITHUB_TOKEN` if set.

When neither has a template, the owner's can't be read (no network, `--offline`), or no remote names an owner or its URL isn't valid, it prints a short description with the declaration as "Key: value" lines (`AI-Generation:`, `Human-Review:`, `Reviewed-by:` and `Assisted-by:` empty: it declares no AI review) and says why. It exits `0` then too, and `2` when a folder offers several templates and none is named, or the named one doesn't exist.

A pull request opened by a bot account (a login ending in `[bot]`, or a GitHub App's token such as a workflow's `GITHUB_TOKEN`) must name the human who reviews it on a line `Responsible person: @login` (see [`--author`](#options-for-pull-requests-and-branches)). `pr-body` adds that line, below the template's comment that asks for it, else at the end, and in the fallback too, unless the text has one already. A comment inside a code block is part of an example, so the line doesn't go there. Where the template never closes a code block or a comment, the check couldn't read the line: `pr-body` prints nothing and stops with exit code `2`. The line is added so:

- `--responsible LOGIN` names the person (with or without `@`; a bot account is refused).
- `--bot` adds the line with the placeholder `@<human login>`, which is no login, so the check fails until it is replaced.
- Without either, it asks `gh` who it is signed in as (not with `--offline`), and adds the placeholder line for a bot or a GitHub App.

When the change is ready, the [developer's guide](#guide) uses this command to prepare the pull request description.

With `--model NAME` (repeated for several), `pr-body` ticks the box of each model as the [gate's ranking](gate.md#naming-a-model) names it (a box `**Claude Opus 5**` takes `Claude Opus 5.5` too, and the declaration keeps `5.5`) and fills in its effort: `--effort`, else `$AISIGNOFF_EFFORT`, else `$CLAUDE_EFFORT` (which Claude Code sets), unless the name gives one (`"Gemini 3 (Google) [effort=pro]"`). A box takes the names that its entry of the ranking would take, so a name without a version ticks only a box without one. Give the version that wrote the change. If the template has boxes for the same model of several vendors, a name without its vendor is a usage error. A model without a box goes into the box **Other:** (several of them separated by commas, as an `Assisted-by` value lists them), and in the "Key: value" fallback into the `Assisted-by` line. So does a second model whose box is taken, such as `Claude Opus 5.5` after `Claude Opus 5`. Only the boxes that the check reads are ticked: those between the last G box and the first H box, outside comments and code. Where the template has no place that names each model as a writer, `pr-body` prints nothing and stops with exit code `2`. It does so too where the template has G boxes and also fills in an `AI-Generation:` or `Assisted-by:` line, since the check could read that line instead of the boxes. Blank key lines next to the boxes are fine. Run it without `--model` then and declare the models by hand.

## template

```bash
aisignoff template                                    # print it
aisignoff template --out .github/PULL_REQUEST_TEMPLATE.md
```

Writes aisignoff's pull request template with one model box per model of the [gate's ranking](gate.md#the-ranking), `- [ ] **Claude Opus 6** (Anthropic) [effort=]`, and a comment that lists the efforts each allows. Run it in the organisation's `.github` repository, whose template is every repository's default, after a change of the ranking. It needs a ranking: `.github/aisignoff-gate.toml`, or the organisation's default.
