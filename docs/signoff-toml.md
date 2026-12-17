# SIGNOFF.toml reference

`SIGNOFF.toml` sits in the repository root. It is the file a person signs off: the rules, the annotations, a person's reviews and the corrections of a commit. It works in one of [two modes](#two-modes): without `[history]` its annotations declare the files, all three levels; with `[history]` the lines are declared by git's history, and `SIGNOFF.toml` never declares an AI review. Every key below is optional except `version`. An invalid level, a malformed table, a file that isn't UTF-8 or can't be read, and an unknown key anywhere are configuration errors (exit code `2`). Every key changes what the file means, so an unknown one is never ignored: it is a typo, or a key of a newer aisignoff, for which the repository sets `requires-aisignoff`.

A pull request that removes an unknown key from the default branch's `SIGNOFF.toml` fails the [check before the merge](pull-requests.md), which reads the default branch's rules: a maintainer merges it past the check, after looking at it closely. A key that an earlier release had and that is gone is named as removed ("'recheck' was removed in aisignoff 0.30: delete it"), and a `version` of an earlier format says that this release no longer reads it; [Upgrading](migrating.md) says what to do.

```toml
version = 4
requires-aisignoff = "0.22"
exclude = ["docs/build/**"]   # the review folder (reviews/) is left out by itself

[[annotations]]
path = "**"
precedence = "closest"
AI-Generation = "G0"
Human-Review = "H2"
Reviewed-by = "Jane Doe"

[history]
enabled = true
default-branch = "main"
undeclared = "baseline"
require-trailers-since = "1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d"
ai-reviews-since = "3f9c2a1e0b7d4c6a8e9f1b2c3d4e5f6a7b8c9d0e"
ignore-whitespace = true
ignore-revs-file = ".git-blame-ignore-revs"

[[commits]]
commit = "6686c01ab3f2e4d5c7a8b9e0f1d2c3b4a5968778"
Human-Review = "H2"
Reviewed-by = "Jane Doe"

[[attestations]]
path = "src/solver.py"
blob = "3f1c9e0d5b6a7c8e9f0a1b2c3d4e5f6a7b8c9d0e"
Human-Review = "H2"
Reviewed-by = "Jane Doe"
```

Every commit hash the file stores is a full one (40 hex digits, or 64 in a SHA-256 repository, where 40 are an abbreviation), and so is every hash of a record file and of the ignore-revs file: an abbreviation is a configuration error, whose message names the full hash where one commit has it (`git rev-parse 6686c01` prints it). An abbreviation would name another commit once another object with the same digits is in a clone. The commands take whatever git resolves and write the full hash.

No key or string value of `SIGNOFF.toml` or of a record file may hold a NUL character (`\u0000`), which no path, branch name or hash can hold: that is a configuration error. Names may hold any other text.

## Two modes

With `[history]` (history mode), git's history declares each line and the annotations only the lines no commit declares; `SIGNOFF.toml` never declares an AI review. Without it (static mode), each file's annotation declares all three levels, `[[commits]]` and `[[attestations]]` are a configuration error, and the results are marked self-declared. The two don't mix; [Annotations and static mode](files.md) compares them. Switching to history mode means deleting the annotations' AI review lines ([Upgrading](migrating.md#to-031)).

## Who writes what

In history mode:

| | `SIGNOFF.toml` | Record files in the review folder (`reviews/*.toml`) |
|---|---|---|
| Written by | a person, or a workflow a person approves (`attest -H`, `correct`, `annotate`) | AI reviewers (`attest -a`) |
| Holds | everything below | `[[attestations]]` with an AI review (A1–A3), its report and its findings, nothing else |
| Never holds | an AI review (`AI-Review`, `AI-Reviewed-by`, `AI-Review-Findings`), not even A0 | a generation, a human review, `Reviewed-by`, a `[[commits]]` entry |
| Grows | as fast as a person signs off | add-only, one file per review |

- **The owner of a line declares its generation**, in the commit that landed it. A wrong one is a mistake that a person corrects, with a `[[commits]]` entry in `SIGNOFF.toml`.
- **AI reviews go only into the review folder:** the review of a change as a `self` record on its branch (one entry per file, with the content that was reviewed), a later one in a pull request of its own. They count in the order they were recorded: by the commit of the default branch that added the record file. An [exact folder move](reviews.md#the-review-folder) carries that recording date forward. The findings of a line are anchored at the last commit that recorded a review of its deepest level, and the reviews one commit records count at once: a review clears them only when it is at least as deep as that anchor, and any later review can raise them, whatever content each saw; each covers only the lines its content had ([The later review counts](reviews.md#the-review-folder)).
- **With `[history]`, `SIGNOFF.toml` never declares an AI review, not even A0.** `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` are a configuration error in every table of it (`[[annotations]]`, `[[commits]]`, `[[attestations]]`), and `annotate`, `init`, `correct` and `attest -H` refuse them. Its AI axis is A0: an annotation's AI review is A0; a `[[commits]]` entry never touches a commit's AI review (a commit's own AI review is A0); an `[[attestations]]` entry records a person's review only. So a person can never set or change an AI finding, as a record file never holds a person's review; protected settings can affect findings: `[history] ai-reviews-since`, which resets every AI review up to one commit to A0 and F- ([Starting the AI reviews fresh](reviews.md#starting-fresh)).
- **The protected settings** are the default branch's: `exclude`, `[history]`, `[review] dir`, which annotations have `precedence = "override"`, the entries of the ignore-revs file, and the gate file (`.github/aisignoff-gate.toml`). A pull request that changes one fails the [check before the merge](pull-requests.md) unless the workflow passes `--allow-protected-change`. A maintainer can commit such a change to the default branch directly. Put changes to scope, mode, attribution, the review folder or the gate in an isolated maintenance pull request.
- **Make it hold on GitHub:** give `SIGNOFF.toml` and the gate file a code owner and require their review, so that a change to them needs a person's approval. aisignoff can't tell who edited a file.

```text
# .github/CODEOWNERS (with "Require review from Code Owners" in the branch protection or ruleset)
/SIGNOFF.toml  @your-login
/.github/aisignoff-gate.toml  @your-login
```

## Top level

| Key | Value |
|---|---|
| `version` | `4`, required. A higher version is of a newer aisignoff, and a configuration error that says so. An earlier one (`1` to `3`) is a configuration error too: see [Upgrading](migrating.md) |
| `requires-aisignoff` | the oldest aisignoff that understands this file, such as `"0.22"` or `"1.2.3"` (`MAJOR.MINOR` or `MAJOR.MINOR.PATCH`, numbers without leading zeros, nothing around them): an older one stops with a configuration error that names this release, instead of an unknown key. Set it when the file uses a key that a release added |
| `exclude` | a glob or list of globs: files that need no declaration |

## Declaration keys

Annotations, `[[commits]]` and `[[attestations]]` use the same keys (case-insensitive), commit messages and pull request descriptions too. With `[history]`, `SIGNOFF.toml` takes the generation and human review keys only, and the AI review keys are for the record files of the review folder (a commit message or pull request description declares generation and human review only); without it, annotations take all of them but `AI-Review-Report`:

| Key | Value |
|---|---|
| `AI-Generation` | `G0`–`G3` |
| `Human-Review` | `H0`–`H3` |
| `AI-Review` | `A0`–`A3` |
| `Assisted-by`, `Reviewed-by`, `AI-Reviewed-by` | a string or a list of strings |
| `AI-Review-Report` | a string: the path of the review's report from the project root, or its URL. In a record file only |
| `AI-Review-Findings` | `"none"`, `"trivial"`, `"minor"`, `"major"` or `"critical"`: what an AI review of A1, A2 or A3 found, shown as the [findings level](levels.md#findings-f0-to-f3). Only next to `AI-Review`, and only read for A1 to A3 |

What a complete declaration needs is on [Levels and findings](levels.md#what-a-valid-declaration-needs).

## `[review]`

| Key | Value |
|---|---|
| `dir` | The review folder relative to the project root. It defaults to `"reviews"`. Set `""` to disable it, which leaves AI review at A0 in history mode. The project's own root, in any spelling (`./././`), and symbolic links are invalid. The folder's files need no declaration. Only its direct `.toml` files are records. With `[history]`, the check before the merge refuses a folder that overlaps the host's `workflows` or `actions` ([Protection](protection.md#protected-inputs)); in static mode nothing checks this. This protected setting changes in a maintenance pull request of its own. See [The review folder](reviews.md#the-review-folder) for exact moves and permitted deletions. |

## `[[annotations]]`

| Key | Value |
|---|---|
| `path` | a glob or list of globs, required. The last matching annotation wins |
| `precedence` | `"closest"` (default): with `[history]`, the commits that wrote a line declare it, and the annotation declares the rest. `"override"`: the annotation alone counts, and the file is declared as a whole |
| declaration keys | without `[history]`: all of them, `AI-Review` required (`annotate` and `init` write A0 unless given another). With `[history]`: `AI-Generation`, `Human-Review`, `Assisted-by`, `Reviewed-by`, and the AI review is A0, never declared |

See [Annotations and static mode](files.md).

## `[history]`

Line-level declarations from git, described in [How a line gets its levels](history.md) and [Reviews](reviews.md).

| Key | Default | Value |
|---|---|---|
| `enabled` | `true` once the table is there | `true` or `false`. To switch from static mode to history, use a maintenance pull request and start with an empty review folder. |
| `default-branch` | `origin`'s default branch, else the one GitHub Actions names, else `main` or `master` | the branch whose commits own the lines; one that isn't here is a configuration error |
| `undeclared` | `"baseline"` | `"baseline"`: lines of a commit that declares nothing take the file-level declaration. `"error"`: `lint` fails |
| `ai-reviews-since` | none | a commit of the default branch, by its full hash (never a branch or tag, which would name another commit after the merge): the AI reviews recorded up to and including that commit count for nothing. Review-folder history is reconstructed from that commit; its configuration and later folder changes must be readable or repaired. An exact review-folder move keeps the original recording date. Later applicable reviews still count ([Starting the AI reviews fresh](reviews.md#starting-fresh)); one that isn't a commit of the default branch is a configuration error |
| `require-trailers-since` | none | a commit of the default branch, by its full hash: `undeclared = "error"` for the commits after it only; one that isn't a commit of the default branch is a configuration error |
| `ignore-whitespace` | `true` | `git blame -w`: whitespace-only changes keep a text line's owner. A binary file or a symlink changes with any of its bytes |
| `ignore-revs-file` | `.git-blame-ignore-revs` if it exists | a file of commits for `git blame` to skip, such as reformatting commits: a relative path inside the project (no `..`), a regular file (not a symbolic link); a file that doesn't exist is a configuration error. Its entries are full commit hashes (never a branch or tag), as `git blame` itself requires; one that a pull request adds names a commit of the default branch's first-parent history, and a file that git ignores doesn't count. |

## `[[commits]]`

Declares or corrects the declaration of one commit, axis by axis. Needs `[history]`: without it, `[[commits]]` is a configuration error. See [Correcting a commit](history.md#correcting-a-commit).

| Key | Value |
|---|---|
| `commit` | the full hash of a commit, required |
| declaration keys | `AI-Generation`, `Human-Review` (at least one) and their names (`Assisted-by`, `Reviewed-by`), a name only next to its level. Never an AI review: the commit's own AI review is A0; an AI review goes into a record file of the review folder |

[`aisignoff correct`](commands.md#correct) writes one. They belong in `SIGNOFF.toml` only: a record file of the review folder can't hold them.

`lint` checks each entry of `SIGNOFF.toml` as the declaration of its commit (the commit's message, corrected by the entry) against the built-in rules (and an entry that a change adds, against the gate), also when the commit owns no line that is checked, such as one that changed only `SIGNOFF.toml`. An axis that neither declares is left out of the check. (`[[attestations]]` only raise reviews, so they can't bring a line below the gate's minimum levels.)

## `[[attestations]]`

Raises the reviews of one file, as of the content that was checked, or of the lines one commit landed. Needs `[history]`, like `[[commits]]`. Written by [`aisignoff attest`](commands.md#attest); see [Raising a review](reviews.md#what-a-review-covers).

| Key | Value |
|---|---|
| `blob` | the full git blob hash of the checked content: the entry covers surviving origins from a matching snapshot in one first-parent file sequence. Give `blob` or `commit`; both only in a record file's `commit = "self"` entry, whose `blob` names the file's content as reviewed, which the check before the merge compares ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)) |
| `commit` | a commit of the default branch, by its full hash (`attest` writes it): the entry covers surviving origins from that commit inside this project, including duplicates ([The lines of one commit](reviews.md#what-a-review-covers)). In a record file, `"self"`: the commit that adds the file, the review of a change before it lands; such an entry that a change adds has `path` and `blob` (`attest --self` writes one per file) |
| `path` | the path of one file (no glob): required with `blob`; optional with `commit`, where it restricts the target to that origin path at the commit. Without it, every origin path in the project at the commit is eligible |
| `Human-Review`, `Reviewed-by` | in `SIGNOFF.toml`: a person's review, the only review an entry there gives |
| `AI-Review`, `AI-Reviewed-by` | in a record file of the review folder: an AI review of A1, A2 or A3 |
| `AI-Review-Report` | in a record file: the report of that review ([The report of a review](reviews.md#the-report-of-a-review); `aisignoff attest --report`), required of a new A2 or A3 |
| `AI-Review-Findings` | in a record file, with `AI-Review`: what that review found, for every line the entry covers (`aisignoff attest --findings`) |

The same tables make up the record files of the [review folder](reviews.md#the-review-folder), where they give only `AI-Review` (A1–A3), `AI-Reviewed-by`, `AI-Review-Report` and `AI-Review-Findings`. An `AI-Generation` or `Assisted-by` in an `[[attestations]]` entry is a configuration error: correct the generation of a commit with a `[[commits]]` entry.

An entry whose file sequence ended, or whose reviewed lines have all changed since, covers no line. [`aisignoff gc`](commands.md#gc) can remove it. A human entry with the same path and blob in more than one sequence gives no credit and fails `lint`.
