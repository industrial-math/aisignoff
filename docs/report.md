# Reports

`lint` says whether everything is declared. The reports show what was declared, from one number per axis down to each line.

## Summary: `aisignoff report`

```
$ aisignoff report
2 files, 34 lines, declared line by line

Generation
  G0         Human                                     23   67.6%
  G1         AI-assisted                                1    2.9%
  G3         AI-autonomous                             10   29.4%

Human review
  H2         Reviewed line by line                     34  100.0%

AI review
  A0         No independent AI review                  23   67.6%
  A1         Context-free check                        11   32.4%

Findings (left open by the independent AI reviews)
  F-         No independent AI review since last change        34  100.0%
```

The shares count files, or lines with `[history]`. Each axis is counted on its own, with an *undeclared* share for what is missing, invalid or has an error about that axis ([how axes are counted](levels.md#how-reports-count-an-axis)). The findings come last: what the last independent AI review of each line found, F- where none has covered it since it last changed ([Findings](levels.md#findings-f0-to-f3)).

- `--files` gives one line per file: its levels (with `[history]`, the share of each combination of levels), where they come from (`SIGNOFF.toml [2]` is the second annotation), and any problems.
- `--json` gives the same per file for other tools: `{"format": 1, "aisignoff": VERSION, "files": [...]}`. With `[history]`, each file has `parts`: runs of lines with one declaration, with `kinds` (where each axis comes from) and `advisory` (lines that haven't landed and wait for their pull request). See [JSON output](#json-output) for every key and [Compatibility](compatibility.md) for what `format` promises.

## Folder tree: `report --tree`

```
$ aisignoff report --tree
                       files  Generation      Human review  AI review        Findings
.                         30  G0 3% · G3 97%  H1 100%       A1 93% · A2 7%   F0 7% · F- 93%
├─ .github/workflows/      6  G3 100%         H1 100%       A1 100%          F- 100%
├─ docs/                   9  G3 100%         H1 100%       A1 100%          F- 100%
├─ src/aisignoff/          8  G3 100%         H1 100%       A1 88% · A2 12%  F0 12% · F- 88%
└─ tests/                  1  G3 100%         H1 100%       A1 100%          F- 100%
```

The level mix of each folder. Folders that hold nothing but one subfolder share a row; files without a valid declaration are always listed under their folder, with the reason. A file more than 200 folders deep stops `--tree` and `--html` with exit code `2`; `report` and `report --json` list it.

| Option | Effect |
|---|---|
| `--depth N` | folders down to depth `N` only (`0`: just the total); `--json` always gives the whole tree |
| `--weight lines` | shares by lines instead of files |
| `--files` | every file, not only the ones with problems |
| `--markdown` | a Markdown table, for the job summary of a CI run |
| `--json` | the whole tree with the counts of each folder |

## The interactive report

```bash
aisignoff report --html aisignoff-report.html --with-source
```

writes a single HTML file, like a coverage report for AI use. It needs no server or internet connection, so it can be opened locally, attached to a release or downloaded from a CI run.

![The folder report of a repository: a sunburst of the folders on the left, the folder table on the right](assets/folder-report.png)

| Option | Effect |
|---|---|
| `--title TITLE` | the page title (default: the repository or folder name) |
| `--with-source` | embeds the text of each file (up to 512 KB each, not binary files) for the line view |
| `--since BASE` | marks what changed since `BASE` (its merge base with `HEAD`), such as `origin/main` in a pull request or the last release tag |

`--with-source` puts the code into the report: share it only with people who may read the repository. Symlinks are never followed.

With `--with-source` the report also carries [highlight.js](https://highlightjs.org) (about 105 KB, BSD-3-Clause) for the syntax colours of the line view. The language comes from the file's name or its `#!` line: Python, Julia, Fortran, MATLAB, LaTeX, TOML and INI, YAML, JSON, shell, Markdown, C, C++, R, Rust, Go, JavaScript, TypeScript, HTML and XML, CSS, Make, CMake, Dockerfile, SQL and diffs. Other files are shown uncoloured.

What it shows:

- **Sunburst.** Each ring is a folder level, each arc as large as its files or lines. Click a folder to zoom in, the centre to go back up.
- **Folder table.** The folders and files of the current folder, with a bar per axis. Sort by a column, for example *Human review* to find the least-reviewed folder.
- **File details.** A file's levels, the names behind them, where they come from and any problems. On GitHub Actions, file names link to the file at that commit.
- **Lines.** A strip of the whole file coloured by each line's level, and with `--with-source` the text itself with the level in the margin, in GitHub's syntax colours. Hover the margin for where a declaration comes from.
- **Changes.** With `--since`, a *Changed* column, a switch to show only what changed, and the changed lines marked `+` in the file details.
- **Find and links.** Type part of a path to jump to it. The address keeps the view, so a link opens the same folder, file and line.

The axis buttons choose what is coloured: **Generation**, **Human review**, **AI review**, or **Findings**, the highest finding the independent AI reviews of a line left open (the last one of the deepest level, and every later one) ([F0 to F3](levels.md#findings-f0-to-f3)), grey for F- (no such review since the line last changed). Each axis has its own ramp from light (level 0) to dark (level 3), the same in light and dark mode. Two figures at the top flag what needs attention: the share of lines at F-, and the share with an open major or critical finding (F2, F3). A folder, which mixes levels, is coloured by:

| Colour | A folder shows |
|---|---|
| **Average** (default) | the weighted average of its levels, between the steps, with a red outline when anything inside is undeclared |
| **Majority** | the level that covers most of its files or lines |
| **Weakest link** | its least-reviewed file, or for generation and findings the highest (for findings, F- counts between F1 and F2) |

Excluded files never appear. Undeclared files are red and don't count towards an average.

### Publishing it

| Where | How |
|---|---|
| CI run | `signoff-lint.yml` and `signoff-badges.yml` upload it as an artifact, and write `report --tree --markdown` to the job summary |
| Release | `signoff-release.yml` attaches it to each release |
| GitHub Pages | `signoff-pages.yml` publishes it on every push to `main` |
| A documentation site | write it into the built site, such as `aisignoff report --html site/signoff/index.html` after the build |

This documentation does the last: [the folder report of aisignoff itself](https://www.industrial-mathematics.org/aisignoff/signoff/).

## The lines of a change: `aisignoff diff`

```
$ aisignoff diff origin/main --declare-from description.md
Changes since origin/main (f4d6052): +1 −0 lines in 1 file(s)

      +lines  -lines  Generation (added)  Human review (added)  AI review (added)  Findings (added)
src/      +1      -0  G3 +1               H1 +1                 A2 +1              F1 +1

Whole repository, by lines:
  Generation: G0 67.6% → 65.7% (-1.9) · G1 2.9% → 2.9% (-0.1) · G3 29.4% → 31.4% (+2.0)
  Human review: H1 0.0% → 2.9% (+2.9) · H2 100.0% → 97.1% (-2.9)
  AI review: A0 67.6% → 65.7% (-1.9) · A1 32.4% → 31.4% (-0.9) · A2 0.0% → 2.9% (+2.9)
  Findings: F1 0.0% → 2.9% (+2.9) · F- 100.0% → 97.1% (-2.9)
```

Like a coverage diff, `diff` shows only what changed since `BASE`: the levels of the added lines, the removed lines (their levels at the base are in `--json`), the attestations the change adds (or entries it changes, with the findings of an A2 or A3 review), and how the repository's shares move. It compares the working tree, so it works before committing, against the merge base of `BASE` and `HEAD`, as GitHub shows a pull request.

Before a pull request is merged, its lines have no landing commit yet. `--declare-from FILE` declares them from its description, as the merge or squash commit will ([details](history.md#lines-that-havent-landed-yet)); the level options (`-g`, `-H`, `--assisted-by` and `--reviewed-by`) declare their generation and human review directly; with `[history]`, their AI review is that of the change's record files, and without it the options leave it to the annotation. Without either, added lines whose commits say an `AI-Generation` show it, with their reviews undeclared. `signoff-pr-diff.yml` writes this to a pull request's job summary.

| Option | Effect |
|---|---|
| `--depth N` | group by folders down to depth `N` (default 1) |
| `--files` | one row per file (not with `--depth`) |
| `--markdown` / `--json` | a Markdown table / everything, machine-readable |

For the same change in the folder report: `aisignoff report --html report.html --with-source --since origin/main`.

## Badges

`aisignoff badge` writes four [shields.io endpoint](https://shields.io/badges/endpoint-badge) files, one per axis, such as `G0 60% · G2 30% · G3 10%`: `aisignoff-generation.json`, `aisignoff-human-review.json`, `aisignoff-ai-review.json` and `aisignoff-findings.json`. The first three turn red and show an undeclared share while anything is missing a valid declaration; the findings badge turns orange with an open major finding and red with a critical one. `--weight lines` weights files by their lines, `--out DIR` sets the folder (default `badges`).

Without `[history]`, each label ends in ` (self-declared)`: the levels are the annotations' ([Two modes](signoff-toml.md#two-modes)).

Publish the files somewhere public, such as a `badges` branch (`signoff-badges.yml` does this), and link them from the README, ideally to the folder report:

```markdown
![AI generation](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/aisignoff-generation.json)
![Human review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/aisignoff-human-review.json)
![AI review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/aisignoff-ai-review.json)
![AI review findings](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/aisignoff-findings.json)
```

raw.githubusercontent.com only serves public repositories.

For a repository that declares its changes in pull requests but not its files, `aisignoff badge --commits` counts the declarations of the merged changes instead (`ai-generation.json`, `ai-human-review.json`, `ai-review.json`; see [badge](commands.md#badge)).

## JSON output

`report --json`, `report --tree --json` and `diff --json` contain `"format": 1` and `"aisignoff"` (the version that wrote it). These are the keys of format 1. New keys may appear; readers ignore keys they don't know. A key whose values are listed here as a fixed set (`mode`, `type`, the values of `kinds`, the levels and findings) gets a new value only with a feature that a repository opts into with `requires-aisignoff`, and the levels and findings get none in 1.x ([contract 6.3](contract.md#63-json-output-format-1)).

`report --json`, `report --tree --json` and `diff --json` also have `mode`: `"history"` when the lines were worked out from git's history, `"static"` when the annotations of `SIGNOFF.toml` declared the files ([Two modes](signoff-toml.md#two-modes)): self-declared, checked against nothing.

**`report --json`:** `files`, a list with one object per file, sorted by path. In history mode it also has `review_entries`, a list with one object per `[[attestations]]` entry, of two kinds:

- **A person's review**, an entry of `SIGNOFF.toml`: `file` is `"SIGNOFF.toml"`. These come first.
- **An AI review**, an entry of a record file: `file` is the record file's path, such as `"reviews/pull12.toml"`.

Both kinds have the same keys.

| Key | Value |
|---|---|
| `file` | the file the entry stands in, relative to the project root |
| `entry` | the entry's number among the `[[attestations]]` of that file, from 1 |
| `path` | the file it reviews, or `null` for every file of `commit` |
| `commit` | the commit it reviews as written, `"self"` for a change's own review, or `null` for a review of a file's content |
| `blob` | the hash of the content it reviews, or `null` |
| `report` | the report an AI review gives in `AI-Review-Report`, or `null` (a record from before 0.59 names it in `AI-Reviewed-by`) |
| `covers_lines` | whether it reaches a line of the report, also where another review of that line wins |

```json
"review_entries": [
  {"file": "SIGNOFF.toml", "entry": 1, "path": "solver.py", "commit": null, "blob": "5626abf…", "report": null, "covers_lines": true},
  {"file": "reviews/pull12.toml", "entry": 1, "path": "solver.py", "commit": "self", "blob": "814f4a4…", "report": "reviews/pull12.md", "covers_lines": false}
]
```

To read AI reviews only, skip the rows of `SIGNOFF.toml`. The report resolves no lines of an excluded file or of one under an override, so an entry kept for such a file can show `false`. `report --tree --json` has no `review_entries`.

Each file object has these keys.

| Key | Value |
|---|---|
| `path` | the file, relative to the project root |
| `AI-Generation`, `Human-Review`, `AI-Review` | the file's level on each axis as declared: a level, an invalid value as written (which `errors` reports), or `null` when it is missing. With `[history]`, this and the other file-level keys are those of the part with the most lines (the first of them on a tie): read `parts`, where the file has them, for the levels of all lines |
| `Findings` | the [findings level](levels.md#findings-f0-to-f3): `F0`–`F3` for findings on a valid A1–A3 review, or `F-` when the review or its findings do not count |
| `AI-Review-Findings` | only where a review gave one: its findings value (`none`, `trivial`, `minor`, `major` or `critical`), in this form however the entry spells it |
| `Assisted-by`, `Reviewed-by`, `AI-Reviewed-by` | lists of names |
| `source` | where the declaration comes from |
| `errors` | list of problems (empty when valid); with `[history]`, those of all parts, each with its lines |
| `parts` | only with `[history]`, and not for a file under [`precedence = "override"`](signoff-toml.md#annotations): a list of runs of lines with one declaration. An override declares the whole file, so its file-level keys hold for every line |

Each part has the six level and name keys above, `Findings` (and `AI-Review-Findings` where given), `source`, `errors`, `lines` (how many), `runs` (a list of `[first, last]` pairs of line numbers, one per run of consecutive lines), `kinds` (an object with one key per axis: where it comes from: `commit` (the line's owner), `branch` (a commit of the change that hasn't landed), `attestation`, `file` (the annotation), `declared` (the description of a pull request, in `check-pr` and `diff`), `required` (nothing gives it where a declaration is needed: the part has an error for it, but not when its lines wait for their pull request, whose description is to give it) or `null` (nothing, and none is needed: a file that no annotation matches has `null` and the error "no declaration")) and `advisory` (`true` for lines that haven't landed and wait for their pull request).

Both `report --json` and `report --tree --json` have `problems`: a list of what `lint` reports about the repository rather than a file (a record that names a commit that doesn't exist, an entry that is wrong), empty when there is none. A consumer that publishes the levels checks it as well as the files' `errors`: `lint` fails on either.

Reports show a branch's lines without a pull request's description. For the levels that a pull request would land with, use `candidate.report` of [`check-pr`](commands.md#check-pr): its `files` are those of `report --json`, and its `pull_request` has the declaration of the change: the six level and name keys, `source`, `AI-Review-Findings` and `errors`. Whether the pull request passes is `candidate.status`.

For an applicable history-mode proposal, `AI-Review` is the [whole-change level](levels.md#ai-review-a0-to-a3). It is the lowest of the highest `self` review for each file that lands a line or unit. An unreviewed file, an overridden file or an empty population gives `A0`. `AI-Reviewed-by` lists distinct reviewer names from the change’s `self` entries at the summary level in record path and entry order. At `A0` the reviewer list is empty. `AI-Review-Findings` shows the worst raw severity of any of the change's `self` entries, including at `A0`. It is `null` only if no entry gives findings. This summary field never declares a file or line.

**`report --tree --json`:** the root folder, with `name` (`"."` for the root, whatever its folder is called; the folder's or file's name below it), `path`, `type` (`dir` or `file`), `files`, `lines`, `errors` (files with errors), `counts` and `children` (the same, one per folder or file). `counts` has one object per axis, each with `files` and `lines`, by level and `undeclared` (a level that is missing, invalid or has an error; where `report --json` has `null` or the invalid value): `lines` counts lines, `files` counts files, a file whose lines have several levels split by their line shares (so `1.75` of two files can be G0; read both as JSON numbers, which may have a fraction); the axis `Findings` counts `F0`–`F3` and `F-` instead. A level that doesn't occur has no key.

A file node is a leaf: `name`, `path`, `type` (`file`), `files` (`1`), `lines`, `levels` (per axis, the level of most of its lines), `declaration` (the six level and name keys, `source`, and `AI-Review-Findings` where a review gave one; the findings level is in `levels`), `errors` (a list of its problems, where a folder gives a number of files), `counts` only where its lines have more than one declaration, and with `[history]`, except under an override, `parts` (`lines`, `runs`, `declaration`, `levels`, `errors`, `advisory`). It has no `children`.

**`diff --json`:**

| Key | Value |
|---|---|
| `base`, `base_name`, `base_tip` | the commit compared with (the merge base of `BASE` and `HEAD`), `BASE` as given, and the commit `BASE` names |
| `files` | how many files changed |
| `history` | whether lines were resolved from history: `true` where `mode` is `"history"` (both are kept) |
| `rows` | one per folder (or file with `--files`): `name`, `added`, `removed`, `levels_added`, `levels_removed` (per axis, lines by level) |
| `total` | the same for the whole change |
| `attested` | attestations the change adds, or entries it changes. A review of a file's content has `path` and `blob`, and no `commit`. A review of a commit's lines has `commit` and `path` (`null` for every file), and no `blob`. The change's own review has `commit` (`"self"`) and `path`, and `blob` if the entry gives one (an entry from before 0.41 can lack it, and its `path` is then `null` if it lacks that too). Each has `levels` (the review levels it gives), and `findings` only if an AI review of A1–A3 gives them |
| `before`, `after` | the repository's shares by lines, per axis and level, in percent (0 to 100) |
| `problems` | what is wrong with the repository (as in `report --json`, but not that no files were found) and with the declaration given (`--declare-from` or the level options): its built-in rules, its findings line and report |
| `notes`, `note` | messages for the reader (`note` is `null` when there is none) |

`lint` has no JSON output: its result is its exit code (0, 1, 2 or 3). `check-pr` always prints JSON, which isn't format 1: see [which of its keys are stable](commands.md#stable-keys).

