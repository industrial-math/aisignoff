# SIGNOFF.toml reference

This page is for anyone who writes or reviews `SIGNOFF.toml` by hand, or a script that reads it. It lists every key, its value and its default, and the format of the record files of the review folder. Most entries are written by commands: [`init`](commands.md#init), [`annotate`](commands.md#annotate), [`attest`](commands.md#attest) and [`correct`](commands.md#correct).

`SIGNOFF.toml` sits in the project root. It is the file a person signs off: the settings, the annotations, a person's reviews and the corrections of commits.

```toml
version = 4
# requires-aisignoff = "1.1"   # only once the file uses a key or value that a 1.x release added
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

## Rules for the whole file

- **TOML, UTF-8.** The file is TOML, read by the Python that runs aisignoff ([contract 4.2.8](contract.md#s4-2-8)). Write TOML 1.0, which every supported Python reads alike. No key or string may hold a NUL character (`\u0000`). The file must be a regular file, not a symbolic link.
- **Every key is understood.** Every key below is optional except `version`. A key that this release doesn't know is a configuration error (exit code `2`), wherever it is: it is a typo, or a key of a newer release, which a repository announces with `requires-aisignoff`. A file that uses a key of a newer release without announcing it isn't supported ([contract 4.2.3](contract.md#s4-2-3)). A key that an earlier release had is named as removed, and [Upgrading](migrating.md) says what to do.
- **Configuration errors** stop every command that needs a valid configuration, such as `lint`, `report` and `check-pr` (exit code `2`): an unknown key, an invalid level, a malformed table, a file that isn't UTF-8 or can't be read. `guide` only reports them, and exits `0`.
- **Declaration keys** (the axis, names, report and findings keys) are matched without regard to case and to spaces around them. Every other key is matched exactly.
- **Full hashes.** Every commit or blob that the file stores is named by its full hash: 40 hex digits, or 64 in a SHA-256 repository, in either case. An abbreviation is a configuration error, whose message names the full hash where one commit has it (`git rev-parse 6686c01` prints it). The commands take whatever git resolves and write the full hash.
- **Globs** in `path` and `exclude` are matched against the whole path from the project root, with case. `*` is any characters but `/`, `**` any characters, `**/` also nothing, `?` one character but `/`. A backslash makes the next character literal; every other character, brackets and `!` included, stands for itself. One leading `./` is left out. See [Annotations](files.md#annotations).

## Two modes

The file declares in one of two modes, which don't mix ([contract 4.5](contract.md#45-static-mode-and-history-mode)):

- **History mode,** with a `[history]` table (unless it sets `enabled = false`): git's history declares each line, and the annotations declare the lines that no commit declares. `SIGNOFF.toml` never declares an AI review; AI reviews are record files of the review folder.
- **Static mode,** without `[history]`: each file's annotation declares all three levels. `[[commits]]` and `[[attestations]]` are configuration errors, the review folder's record files are inactive, and results are marked self-declared.

[Annotations and static mode](files.md) compares the two, and says how to [switch](files.md#switching-modes).

## Who writes what

In history mode:

| | `SIGNOFF.toml` | Record files of the review folder (`reviews/*.toml`) |
|---|---|---|
| Written by | a person, or a workflow a person approves (`attest -H`, `correct`, `annotate`) | AI reviewers (`attest -a`) |
| Holds | settings, annotations, a person's reviews, corrections of commits | AI reviews (A1 to A3) with their findings and report |
| Never holds | an AI review (`AI-Review`, `AI-Reviewed-by`, `AI-Review-Findings`), not even A0 | a generation, a person's review, a correction |
| Grows | as a person signs off | add-only: one file per recorded review |

- **The owner of a line declares its generation and human review,** in the commit that landed it ([How a line gets its levels](history.md)). A wrong declaration is corrected by a person with a `[[commits]]` entry.
- **An AI review is only a record file.** The review of a change is a `self` record on its branch; a later review comes in a pull request of its own ([Reviews](reviews.md)). A person can't set or change an AI review in `SIGNOFF.toml`, with two exceptions: `ai-reviews-since` resets every AI review up to a commit, and an annotation with `precedence = "override"` declares its files as a whole, at A0.
- **The whole file is protected** once either side of a change uses history mode, as are the gate file and the ignore-revs file. [Protection](protection.md) reports a pull request that changes them; the host decides who may land it. aisignoff can't tell who edited a file: give `SIGNOFF.toml` and the gate file a code owner and require their review.

```text
# .github/CODEOWNERS (with "Require review from Code Owners" in the branch protection or ruleset)
/SIGNOFF.toml  @your-login
/.github/aisignoff-gate.toml  @your-login
```

## Top level

| Key | Value |
|---|---|
| `version` | `4`, required. A higher version is a format of a newer release; an earlier one (`1` to `3`) is no longer read ([Upgrading](migrating.md)). Both are configuration errors |
| `requires-aisignoff` | the oldest release that understands this file, such as `"1.2"` or `"1.2.3"`: `MAJOR.MINOR` or `MAJOR.MINOR.PATCH`, each part `0` or digits without a leading zero, with nothing around them. An older release stops with a message that names it, instead of an unknown key. Set it when the file uses a key or value that a release added |
| `exclude` | a glob or list of globs: files that need no declaration ([Which files are checked](files.md#which-files-are-checked)) |

## Declaration keys

The same keys declare in annotations, `[[commits]]`, `[[attestations]]` and record files, and in commit messages and pull request descriptions ([How a line gets its levels](history.md)):

| Key | Value |
|---|---|
| `AI-Generation` | `G0` to `G3` |
| `Human-Review` | `H0` to `H3` |
| `AI-Review` | `A0` to `A3` |
| `Assisted-by`, `Reviewed-by`, `AI-Reviewed-by` | a string or a list of strings: the names |
| `AI-Review-Report` | a string: the path of the review's report from the project root, or its URL. In a record file only |
| `AI-Review-Findings` | `"none"`, `"trivial"`, `"minor"`, `"major"` or `"critical"`: the most severe finding of an AI review of A1 to A3, shown as the [findings level](levels.md#findings-f0-to-f3). Only next to `AI-Review` |

Levels are upper case. Which names each level needs is on [Levels and findings](levels.md#what-a-valid-declaration-needs). Where each key may stand:

| Table | Takes |
|---|---|
| `[[annotations]]`, history mode | `AI-Generation`, `Human-Review`, `Assisted-by`, `Reviewed-by` |
| `[[annotations]]`, static mode | all but `AI-Review-Report`; `AI-Review` is required |
| `[[commits]]` | `AI-Generation`, `Human-Review`, `Assisted-by`, `Reviewed-by` |
| `[[attestations]]` of `SIGNOFF.toml` | `Human-Review`, `Reviewed-by` |
| `[[attestations]]` of a record file | `AI-Review`, `AI-Reviewed-by`, `AI-Review-Report`, `AI-Review-Findings` |

A key in a table that doesn't take it is a configuration error.

## `[review]`

| Key | Default | Value |
|---|---|---|
| `dir` | `"reviews"` | the review folder, relative to the project root. `""` disables it: in history mode every AI review is then A0. The project root in any spelling (`"."`, `"././"`) is a configuration error |

The folder's files need no declaration. Only the `.toml` files directly in it that git doesn't ignore are record files; files in its subfolders are never read. Neither the folder, a folder above it, nor a record file may be a symbolic link. In history mode, the check before the merge refuses a folder that overlaps `workflows` or `actions` under `.github`, `.gitlab`, `.forgejo` or `.gitea`, whatever `GIT_HOST` says ([Protection](protection.md)). Moving the folder, disabling it and enabling it follow the rules of [contract 4.4.7](contract.md#s4-4-7).

## `[[annotations]]`

| Key | Default | Value |
|---|---|---|
| `path` | required | a glob or list of globs. The last annotation that matches a file counts |
| `precedence` | `"closest"` | `"closest"`: in history mode, the commits that wrote a line declare it, and the annotation declares the rest. `"override"`: the annotation alone declares the file, as a whole, with AI review A0 in history mode; reviews and findings of its lines don't count |
| declaration keys | | see [above](#declaration-keys) |

In static mode, `annotate` and `init` write `AI-Review = "A0"` when no AI review is given. See [Annotations](files.md#annotations).

## `[history]`

The table turns on history mode ([How a line gets its levels](history.md), [Reviews](reviews.md)).

| Key | Default | Value |
|---|---|---|
| `enabled` | `true` | `false` keeps the table and uses static mode |
| `default-branch` | the branch `origin` names as its default, else the one the CI's event names, else `main` or `master` | the branch whose first-parent history owns the lines. One that doesn't exist is a configuration error, except for `lint --landed`, which doesn't look it up |
| `undeclared` | `"baseline"` | what a line gets whose owner declares nothing. `"baseline"`: the file's annotation. `"error"`: `lint` fails |
| `require-trailers-since` | none | the full hash of a commit of the default branch: `undeclared = "error"` for the commits after it only |
| `ai-reviews-since` | none | the full hash of a commit of the default branch: the record files recorded at or before it count for no line. Reviews recorded later count ([Fix mistakes](fixing.md)) |
| `ignore-whitespace` | `true` | `git blame -w`: a change of whitespace only keeps a text line's owner. A binary file, an empty file or a symbolic link changes with any of its bytes |
| `ignore-revs-file` | `".git-blame-ignore-revs"` if it exists | a file of commits for `git blame` to ignore where it can, such as reformatting commits ([below](#the-ignore-revs-file)) |

A setting that names a commit or file that doesn't exist is a configuration error (exit code `2`). A branch or tag is no value for the two commit settings: after the next merge, it would name another commit.

### The ignore-revs file

- **The path** is relative to the project root, inside it (no `..`), and a regular file, not a symbolic link or a folder. A file that git ignores doesn't count.
- **Each line** holds one entry: the full hash of a commit, in either case. The text from the first `#` on is a comment, and whitespace around the rest is left out. A line ends with a line feed, or a carriage return and a line feed.
- **Unusable** (exit code `2`): any other carriage return; an entry of 4 to 64 hex digits that isn't a full hash; a file that can't be read. An entry that names no commit fails `lint` (exit code `1`).
- **A pull request** that adds an entry names a commit of the default branch's first-parent history: list a reformatting in a follow-up, by the commit that landed it.

A commit in the file can still own lines: those git finds no earlier line for, such as lines it added. `lint --strict` warns about a listed merge, and `lint` notes a listed commit that declares levels or looks like a pull request.

## `[[commits]]`

Declares or corrects the declaration of one commit, axis by axis. Needs history mode. [`aisignoff correct`](commands.md#correct) writes one; [Fix mistakes](fixing.md) says when.

| Key | Value |
|---|---|
| `commit` | required: the full hash of a commit of the default branch's first-parent history |
| `AI-Generation`, `Human-Review` | at least one: the axes it replaces |
| `Assisted-by`, `Reviewed-by` | the names, each only next to its level |

- **Axis by axis.** An axis the entry gives replaces the commit message's; the others stay. Of several entries for one commit, the last that gives an axis counts.
- **Never an AI review.** A commit's own AI review is A0; an AI review of its lines is a record file (`attest --commit`).
- **Checked as a declaration.** `lint` checks each entry with the commit's message against the rules of a declaration, also where the commit owns no line, such as a commit that only changed `SIGNOFF.toml`. An entry that a pull request adds is also checked against the gate. An entry for a commit inside a merged pull request is an error: that commit declares nothing.

## `[[attestations]]`

In `SIGNOFF.toml`, an entry records a person's review. Needs history mode. [`aisignoff attest -H`](commands.md#attest) writes one.

| Key | Value |
|---|---|
| `path` | the path of one file from the project root, not a glob |
| `blob` | the full git blob hash of the content that was reviewed |
| `commit` | the full hash of a commit of the default branch: a review of the lines that commit landed |
| `Human-Review`, `Reviewed-by` | the person's review, required |

**Targets.** Give `path` and `blob` (a review of that content of the file), or `commit` (a review of the lines that commit landed), optionally with `path` (only those in one file, named as the commit had it, which the commit must have changed and still have). [Reviews](reviews.md) says which lines each covers.

**Ties.** Where several entries cover a line, the highest level counts, and of the entries of that level, the last one gives the names. A person's review of a content whose path and blob occur in more than one file sequence gives no credit and fails `lint`: record it again under the file's current path, or as a review of a commit.

An entry that covers no line any more can be deleted with [`aisignoff gc`](commands.md#gc).

## Record files

The record files of the review folder hold AI reviews. They use the same `[[attestations]]` tables, with other keys. [`aisignoff attest -a`](commands.md#attest) writes them, one new file per call ([Record a review](record-a-review.md)).

```toml
version = 1

[[attestations]]
commit = "self"
path = "src/solver.py"
blob = "3f1c9e0d5b6a7c8e9f0a1b2c3d4e5f6a7b8c9d0e"
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI) [effort=high]"
AI-Review-Report = "reviews/pull14.md"
AI-Review-Findings = "minor"
```

- **The file** holds an optional `version = 1`, which `attest` writes, and at least one `[[attestations]]` table. No other key.
- **`AI-Review`** is `A1`, `A2` or `A3`, required.
- **`AI-Reviewed-by`** is a string or a list of strings, required: the reviewing models. At least one name has a letter or digit.
- **`AI-Review-Findings`** is required of an entry that a pull request adds. It is read without regard to case, to whitespace and `*`, `_` and `` ` `` around it, and to `.` and `!` at its end.
- **`AI-Review-Report`** is the path or URL of the report, not blank. A new A2 or A3 entry requires it; the gate checks what it names ([The gate](gate.md)).
- **`path`** names one file from the project root. An absolute path, an empty, `.` or `..` segment, a trailing `/`, `*` and `?` are errors.

**The target** is one of these; every other combination is a configuration error:

| Keys | What a landed entry covers | Added by a pull request |
|---|---|---|
| `commit = "self"`, `path`, `blob` | the lines its recording commit lands in the file | only by the change it reviews, which compares `path` and `blob` with the committed content |
| `commit = "self"`, `path` | the same | never |
| `commit = "self"` | the lines its recording commit lands, in every file | never |
| `path`, `blob` | the lines of that content in the file | only by a pull request that only adds reviews |
| `commit` = a hash | the lines that commit landed | only by a pull request that only adds reviews |
| `commit` = a hash, `path` | the same, in one file | only by a pull request that only adds reviews |

`"self"` names the *recording commit*: the commit of the default branch's first-parent history that added the record file, for a pull request its merge or squash commit.

**Add-only.** A landed record file is never rewritten. A pull request may add record files, delete one that covers no line or can't be read, or move the whole folder ([contract 4.4.4](contract.md#s4-4-4)). The order in which reviews count is the order in which the default branch recorded them ([Reviews](reviews.md)).
