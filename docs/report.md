# Reports and badges

This page is for anyone who wants to see what a repository declares, and for maintainers who publish it. At the end you can read the levels of a repository from one number per axis down to each line, see what a change adds, publish a folder report and badges, and read the JSON output in your own tools.

`aisignoff lint` says whether everything is declared. The reports say what is declared:

| Command | Shows |
|---|---|
| `aisignoff report` | the shares of each level, per axis |
| `aisignoff report --tree` | the level mix of each folder |
| `aisignoff report --html FILE` | an interactive folder report, down to each line |
| `aisignoff diff BASE` | the levels of the lines a change adds |
| `aisignoff badge` | one badge per axis |

Each axis is counted on its own: generation, human review, AI review, and the findings the AI reviews left open ([Levels and findings](levels.md)). What is missing, invalid or has an error on an axis counts as *undeclared* there. With `[history]` the shares count lines; without it, files. A report returns `0` when it ran, whatever the declarations are.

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

The findings come last: what the last independent AI review of each line found, or F- where none has covered the line since it last changed.

- `--files` gives one line per file: its levels (with `[history]`, the share of each combination of levels), where they come from (`SIGNOFF.toml [2]` is the second annotation), and any problems.
- `--json` gives the same per file for other tools ([JSON output](#json-output)).
- `--landed` reads `HEAD` as a commit of the default branch, such as a release's ([Set up CI](ci.md#releases)).

Lines that haven't landed yet, on a branch, show the generation their commit says, or the annotation; the pull request's description declares them when it lands. `report` doesn't read a description: for the levels a pull request would land with, use [`diff --declare-from`](#the-lines-of-a-change-aisignoff-diff).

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

Folders that hold nothing but one subfolder share a row. Files without a valid declaration are always listed under their folder, with the reason. A file more than 200 folders deep stops `--tree` and `--html` with exit code `2`; `report` and `report --json` list it.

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

![The folder report of an example repository, in its folder src/ with the axis Human review and the folder colour Weakest link: a sunburst of the folders on the left, the folder table on the right](assets/folder-report.png)

| Option | Effect |
|---|---|
| `--title TITLE` | the page title (default: the repository or folder name) |
| `--with-source` | embeds the text of each file (up to 512 KB each, not binary files) for the line view |
| `--since BASE` | marks what changed since `BASE` (its merge base with `HEAD`), such as `origin/main` in a pull request or the last release tag |

`--with-source` puts the code into the report: share it only with people who may read the repository. Symbolic links are never followed. With `--with-source` the report also carries [highlight.js](https://highlightjs.org) (about 105 KB, BSD-3-Clause) for the syntax colours of the line view. The language comes from the file's name or its `#!` line: Python, Julia, Fortran, MATLAB, LaTeX, TOML and INI, YAML, JSON, shell, Markdown, C, C++, R, Rust, Go, JavaScript, TypeScript, HTML and XML, CSS, Make, CMake, Dockerfile, SQL and diffs. Other files are shown without colours.

What it shows:

- **Sunburst.** Each ring is a folder level, each arc as large as its files or lines. Click a folder to zoom in, the centre to go back up.
- **Folder table.** The folders and files of the current folder, with a bar per axis. Sort by a column, for example *Human review* to find the least-reviewed folder.
- **File details.** A file's levels, the names behind them, where they come from and any problems. On GitHub Actions, file names link to the file at that commit.
- **Lines.** A strip of the whole file coloured by each line's level, and with `--with-source` the text itself with the level in the margin. Hover over the margin to see where a declaration comes from.
- **Changes.** With `--since`, a *Changed* column, a switch to show only what changed, and the changed lines marked `+` in the file details.
- **Find and links.** Type part of a path to jump to it. The address keeps the view, so a link opens the same folder, file and line.

The axis buttons choose what is coloured: **Generation**, **Human review**, **AI review** or **Findings**. Findings show the highest finding the independent AI reviews of a line left open (that of the last review of the deepest level, and of every later one), and grey for F-. Each axis has its own ramp from light (level 0) to dark (level 3), the same in light and dark mode. Two figures at the top flag what needs attention: the share of lines at F-, and the share with an open major or critical finding (F2, F3).

A folder mixes levels. It is coloured by one of:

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

Write it outside the work tree in CI, or `lint` counts it as an undeclared file. The [example workflows](ci.md#example-workflows) do. This documentation publishes [the folder report of AIsignoff itself](https://www.industrial-mathematics.org/aisignoff/signoff/).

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

Like a coverage diff, `diff` shows what changed since `BASE`: the levels of the added lines, the removed lines (their levels at the base are in `--json`), the review entries the change adds or changes (with the findings of an A1–A3 review), and how the repository's shares move. It compares the working tree with the merge base of `BASE` and `HEAD`, as GitHub shows a pull request, so it works before you commit. It is an estimate; the check of a pull request is [`check-pr`](pull-requests.md).

A pull request's lines have no landing commit yet. Declare them for `diff` in one of two ways:

- `--declare-from FILE` reads the pull request's description, as the merge or squash commit's message will be. `--author NAME` says who the human review of ticked boxes is by.
- The level options `-g`, `-H`, `--assisted-by` and `--reviewed-by` give their generation and human review directly.

With `[history]`, their AI review is that of the change's record files; without it, the annotation's. Without either way, added lines whose commits give an `AI-Generation` show it, with their reviews undeclared. `signoff-pr-diff.yml` writes the output to a pull request's job summary.

| Option | Effect |
|---|---|
| `--depth N` | group by folders down to depth `N` (default 1) |
| `--files` | one row per file (not with `--depth`) |
| `--markdown` / `--json` | a Markdown table / everything, machine-readable |

For the same change in the folder report: `aisignoff report --html report.html --with-source --since origin/main`.

## Badges

`aisignoff badge` writes four [shields.io endpoint](https://shields.io/badges/endpoint-badge) files, one per axis, such as `G0 60% · G2 30% · G3 10%`: `aisignoff-generation.json`, `aisignoff-human-review.json`, `aisignoff-ai-review.json` and `aisignoff-findings.json`. The first three turn red and show an undeclared share while anything lacks a valid declaration. The findings badge turns orange with an open major finding and red with a critical one. `--weight lines` weights files by their lines; `--out DIR` sets the folder (default `badges`). Without `[history]`, each label ends in ` (static)`: the levels are the annotations', and nothing ties them to a commit, a review record or the gate ([Annotations and static mode](files.md)).

Publish the files somewhere public, such as a `badges` branch (`signoff-badges.yml` does this), and link them from the README, ideally to the folder report:

```markdown
![AI generation](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/aisignoff-generation.json)
![Human review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/aisignoff-human-review.json)
![AI review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/aisignoff-ai-review.json)
![AI review findings](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/aisignoff-findings.json)
```

raw.githubusercontent.com serves public repositories only.

A repository that declares its pull requests but not its files can count changes instead: `aisignoff badge --commits` counts the declaration of each merged change and writes `ai-generation.json`, `ai-human-review.json` and `ai-review.json` ([`badge`](commands.md#badge)).

## JSON output

`report --json`, `report --tree --json` and `diff --json` write an object with `"format": 1` and `"aisignoff"`, the version that wrote it. This section lists the keys of format 1, which every 1.x release keeps ([contract 6.3](contract.md#63-json-output-format-1)):

- New keys may appear, in an object whose keys are names. An object keyed by axes or levels (`counts`, `levels`, `levels_added`, `levels_removed`) keeps its keys. A reader ignores keys it doesn't know, and checks `format`.
- The order of an array is covered only where this section gives it; the order of a folder's `children` isn't covered.
- A key whose values are listed here as a fixed set (`mode`, `type`, the values of `kinds`) gets a new value only with a feature that a repository opts into with `requires-aisignoff`. The levels and findings get no new value in 1.x.
- The text of messages and of `source` isn't covered.

All three have `mode`: `"history"` when the lines were worked out from git's history, `"static"` when the annotations of `SIGNOFF.toml` declared the files, and nothing ties them to a commit, a review record or the gate.

`lint` has no JSON output: its result is its exit code. `check-pr` always prints JSON, which isn't format 1: see [which of its keys are stable](commands.md#stable-keys).

### `report --json`

| Key | Value |
|---|---|
| `files` | one object per file, sorted by path |
| `problems` | what `lint` reports about the repository rather than a file (a record that names a commit that doesn't exist, an entry that is wrong), empty when there is none |
| `review_entries` | only in history mode: one object per `[[attestations]]` entry |

A tool that publishes the levels checks `problems` as well as the files' `errors`: `lint` fails on either.

**A file** has these keys:

| Key | Value |
|---|---|
| `path` | the file, relative to the project root |
| `AI-Generation`, `Human-Review`, `AI-Review` | the file's level on each axis as declared: a level, an invalid value as written (which `errors` reports), or `null` when it is missing. With `[history]`, this and the other file-level keys are those of the part with the most lines (the first of them on a tie): read `parts`, where the file has them, for the levels of all lines |
| `Findings` | the findings level: `F0`–`F3` for findings of a valid A1–A3 review, or `F-` when the review or its findings don't count |
| `AI-Review-Findings` | only where a review gave one: its findings value (`none`, `trivial`, `minor`, `major` or `critical`), in this form however the entry spells it |
| `Assisted-by`, `Reviewed-by`, `AI-Reviewed-by` | lists of names |
| `source` | where the declaration comes from |
| `errors` | a list of problems, empty when the declaration is valid; with `[history]`, those of the parts that aren't advisory, each with its lines. An advisory part's errors stay in the part: they show what its pull request still has to declare, and `lint` doesn't fail on them |
| `parts` | only with `[history]`, and not for a file under [`precedence = "override"`](signoff-toml.md#annotations): a list of runs of lines with one declaration. An override declares the whole file, so its file-level keys hold for every line |

**A part** has the six level and name keys, `Findings` (and `AI-Review-Findings` where given), `source` and `errors`, and:

| Key | Value |
|---|---|
| `lines` | how many lines it has |
| `runs` | a list of `[first, last]` pairs of line numbers, one per run of consecutive lines, ascending, from 1 |
| `kinds` | an object with one key per axis, saying where its level comes from (below) |
| `advisory` | `true` for lines that haven't landed and wait for their pull request |

The values of `kinds`:

| Value | The level comes from |
|---|---|
| `commit` | the line's owner, the commit that landed it |
| `branch` | a commit of the change that hasn't landed |
| `attestation` | a review entry |
| `file` | the annotation |
| `declared` | the description of a pull request, in `check-pr` and `diff` |
| `required` | nothing, where a declaration is needed: the part has an error for it, but not when its lines wait for their pull request, whose description is to give it |
| `null` | nothing, and none is needed: a file that no annotation matches has `null` and the error "no declaration" |

**A review entry** stands for an entry of one of two kinds: **a person's review**, an entry of `SIGNOFF.toml` (`file` is `"SIGNOFF.toml"`; these come first), or **an AI review**, an entry of a record file (`file` is its path, such as `"reviews/pull12.toml"`). Both have the same keys:

| Key | Value |
|---|---|
| `file` | the file the entry is in, relative to the project root |
| `entry` | the entry's number among the `[[attestations]]` of that file, from 1 |
| `path` | the file it reviews, or `null` for every file of `commit` |
| `commit` | the commit it reviews as written, `"self"` for a change's own review, or `null` for a review of a file's content |
| `blob` | the hash of the content it reviews, or `null` |
| `report` | the report an AI review gives in `AI-Review-Report`, or `null` (also for a record of a 0.x release that names it in `AI-Reviewed-by`: [Records of 0.x releases](limitations.md#records-and-messages-of-0x-releases)) |
| `covers_lines` | whether it reaches a line of the report, also where another review of that line wins |

```json
"review_entries": [
  {"file": "SIGNOFF.toml", "entry": 1, "path": "solver.py", "commit": null, "blob": "5626abf…", "report": null, "covers_lines": true},
  {"file": "reviews/pull12.toml", "entry": 1, "path": "solver.py", "commit": "self", "blob": "814f4a4…", "report": "reviews/pull12.md", "covers_lines": false}
]
```

To read AI reviews only, skip the rows of `SIGNOFF.toml`. The report resolves no lines of an excluded file or of one under an override, so an entry kept for such a file can show `false`.

### `report --tree --json`

The root folder, and in `children` one node per folder or file below it. `problems` is at the top, as in `report --json`; there is no `review_entries`. The JSON has every file at every depth, whatever `--depth` and `--files` say. A folder below the root that holds nothing but one folder shares a node with it: its `name` joins both with `/` (`a/b`), and its `path` is the inner folder's.

**A folder** has `name` (`"."` for the root, whatever its folder is called; the folder's name below it), `path`, `type` (`"dir"`), `files`, `lines`, `errors` (how many files have errors), `counts` and `children`.

`counts` has one object per axis, each with `files` and `lines`, by level and `undeclared` (a level that is missing, invalid or has an error; where `report --json` has `null` or the invalid value). `lines` counts lines and `files` counts files; a file whose lines have several levels is split by their line shares, so `1.75` of two files can be G0. Read both as JSON numbers, which may have a fraction. The axis `Findings` counts `F0`–`F3` and `F-` instead. A level that doesn't occur has no key.

**A file** is a leaf, without `children`: `name`, `path`, `type` (`"file"`), `files` (`1`), `lines`, `levels` (per axis, the level of most of its lines, counted as in `counts`: `undeclared` where it is missing, invalid or has an error), `declaration` (as declared, as in `report --json`: that of the part with the most lines, an invalid value as written; the six level and name keys, `source`, and `AI-Review-Findings` where a review gave one; the findings level is in `levels`), `errors` (a list of its problems, where a folder gives a number of files), `counts` only where its lines have more than one declaration, and with `[history]`, except under an override, `parts` (`lines`, `runs`, `declaration`, `levels`, `errors`, `advisory`). So a landed `G9` is `G9` in `declaration` and `undeclared` in `levels`, and a file whose parts differ can have `levels` other than its `declaration`.

### `diff --json`

| Key | Value |
|---|---|
| `base`, `base_name`, `base_tip` | the commit compared with (the merge base of `BASE` and `HEAD`), `BASE` as given, and the commit `BASE` names |
| `files` | how many files changed |
| `history` | whether lines were resolved from history: `true` where `mode` is `"history"` (both are kept) |
| `rows` | one per folder (or file with `--files`): `name`, `added`, `removed`, `levels_added`, `levels_removed` (per axis, lines by level) |
| `total` | the same for the whole change |
| `attested` | review entries the change adds, or entries it changes. A review of a file's content has `path` and `blob`, and no `commit`. A review of a commit's lines has `commit` and `path` (`null` for every file), and no `blob`. The change's own review has `commit` (`"self"`) and `path`, and `blob` if the entry gives one (an entry of a 0.x release can lack it, and its `path` is then `null` if it lacks that too). Each has `levels` (the review levels it gives), and `findings` only if an AI review of A1–A3 gives them |
| `before`, `after` | the repository's shares by lines, per axis and level, in percent (0 to 100) |
| `problems` | what is wrong with the repository (as in `report --json`, but not that no files were found) and with the declaration given (`--declare-from` or the level options): its built-in rules, its findings line and report |
| `notes`, `note` | messages for the reader (`note` is `null` when there is none) |

### The levels a pull request would land with

`check-pr` has them in `candidate.report`, when `candidate.status` is `0`: its `files` are those of `report --json`, and its `pull_request` has the declaration of the change (the six level and name keys, `source`, `AI-Review-Findings` and `errors`). `candidate.report` isn't format 1 and may change in any release.

In history mode, the `AI-Review` of `pull_request` is the [AI review of the change as a whole](levels.md#ai-review-a0-to-a3). `AI-Reviewed-by` lists the distinct reviewer names of the change's `self` entries at the summary level, in the order of their record files and entries, and is empty at `A0`. `AI-Review-Findings` is the worst severity any of the change's `self` entries gives, also at `A0`, and `null` only when none gives findings. This summary never declares a file or a line; the [contract](contract.md#63-json-output-format-1) defines it.
