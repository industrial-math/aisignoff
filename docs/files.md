# Annotations and static mode

This page explains how `SIGNOFF.toml` declares files by path, with **annotations**, and the two modes a repository can declare in. Read it when you set up a repository, or when you declare files that history can't, such as vendored code.

## Two modes

| | History mode (`[history]`) | Static mode (no `[history]`) |
|---|---|---|
| A line's levels | its owner's: the commit that landed it ([How a line gets its levels](history.md)) | its file's annotation |
| Annotations | the declaration of lines whose commit declares nothing; generation and human review only, the AI review is A0 | the declaration, all three levels |
| AI reviews | the record files of the [review folder](reviews.md#the-review-folder) | in the annotation |
| `[[commits]]`, `[[attestations]]`, `attest`, `correct` | available | a configuration error, refused |
| The [gate](gate.md) | applies before the merge | none; `check-pr` still checks the description and the file declarations |
| Results | worked out from git's history | marked *static* in the reports, the badges and `--json` (`"mode": "static"`) |

The two don't mix: a repository lets its history declare its lines, or declares its files by hand. History mode is the one for code developed through pull requests. Static mode suits a repository that declares little and has no review workflow, such as a folder of results or a paper. In both modes the levels are claims; static mode ties them to no commit, no review record and no gate ([known limitations](limitations.md#static-declarations)).

## Annotations

```toml
version = 4
exclude = ["build/**"]

[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H2"
Reviewed-by = "Jane Doe"

[[annotations]]
path = ["results/**", "figures/*.pdf"]
AI-Generation = "G2"
Human-Review = "H1"
Assisted-by = "Claude Opus 5.5 (Anthropic)"
Reviewed-by = "Jane Doe"
```

- **The last matching annotation wins.** Put the general default first and the exceptions after it.
- **`path`** is one glob or a list of them. `lint` warns about an annotation that matches no file, and `lint --strict` fails on it.
- **Names** (`Assisted-by`, `Reviewed-by`) take a string or a list.
- **The AI review:** in history mode, an annotation gives none: `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` are a configuration error, and its AI review is A0. In static mode it gives all three levels, `AI-Review` included.

A glob is matched against the whole path of a file from the project root, with its case:

| Pattern | Matches |
|---|---|
| `*` | any characters except `/` |
| `**` | any characters, `/` included; `**/` also matches nothing, so `**/x.py` matches `x.py` in the root |
| `?` | one character except `/` |
| `\` | makes the next character literal: `\*`, `\?`, `\\` |
| anything else | itself, `[`, `]`, `!` and a leading or trailing `/` included |

One leading `./` is left out. So `./**/x.py` matches `x.py` in the root, and `/x.py`, `X.py` and `src/` (a folder, which is no file) don't. Write `src/**` for a folder. `exclude` and the paths of the gate's rules use the same globs.

### Writing annotations

Write annotations by hand or with `aisignoff annotate`:

```bash
aisignoff annotate results/ -g G2 -H H1 \
    --assisted-by "Claude Opus 5.5 (Anthropic)" \
    --reviewed-by "Jane Doe"
```

- Each call appends one annotation for all the paths it is given.
- An existing file is matched exactly, even with `*` in its name. A folder becomes `folder/**`. Anything else is a glob, which must be quoted and is read from the current directory.
- It refuses an incomplete declaration, and in history mode one below the gate's minimum levels, and then leaves `SIGNOFF.toml` unchanged.
- In static mode, `-a` with `--ai-reviewed-by` and `--findings` declares the AI review; without `-a`, it writes `AI-Review = "A0"`.

## `precedence = "override"`

In history mode, each line is declared by the commit that wrote it, and an annotation only declares the lines whose commits declare nothing (`precedence = "closest"`, the default). An annotation with `precedence = "override"` declares its files as a whole instead:

```toml
[[annotations]]
path = "vendor/**"
precedence = "override"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Jane Doe"
```

- Its files are never resolved line by line. That suits vendored or generated code.
- Their AI review is A0, and their findings F-: no review of them counts, and the check before the merge refuses a new `self` entry of them.
- `SIGNOFF.toml` is protected, so a change of which files an override covers is reported by [Protection](protection.md).

## Which files are checked

- **In a git repository:** the tracked files, and the untracked files that git doesn't ignore. If git can't be run there, aisignoff stops, rather than check ignored files.
- **Outside git:** every file below the root.
- **In [`check-pr`](commands.md#check-pr):** the files and symbolic links of the committed candidate.
- **Never:** `SIGNOFF.toml` itself, the files of the review folder, and anything that matches `exclude`.

aisignoff never reads a declaration from the content of a file: declarations come from `SIGNOFF.toml`, the review folder and git. It opens a file only to count its lines and see whether it is binary, to show its text in the folder report (`report --with-source`), and to pass the ignore-revs file on to git.

## Switching modes

Neither switch changes levels silently: each is refused until the configuration is consistent.

- **To history mode:** add `[history]`, and delete the AI review keys of every annotation. The review folder must start without tracked files. The proposed gate file must be usable.
- **To static mode:** remove `[history]` (or set `enabled = false`), delete the `[[commits]]` and `[[attestations]]` entries, and give every annotation its `AI-Review`. Delete the ones that cover no line first, in a change of their own (`aisignoff gc`). One that still covers lines is withdrawn only by a commit on the default branch directly ([On the default branch directly](reviews.md#on-the-default-branch-directly)): the check before the merge refuses a pull request that leaves history mode and drops it ([known limitations](limitations.md#static-declarations)). Leave the review folder as it is; its record files stop counting.

Both are changes of `SIGNOFF.toml`, which [Protection](protection.md) reports. The contract has the details ([4.5](contract.md#45-static-mode-and-history-mode), [6.8](contract.md#68-the-check-of-a-pull-request)).
