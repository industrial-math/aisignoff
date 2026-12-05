# Declaring files

A file's declaration comes from `SIGNOFF.toml`. With [line-level declarations](history.md), this file-level declaration is the fallback for lines that git doesn't declare. aisignoff never reads the content of a file for a declaration: everything it knows comes from `SIGNOFF.toml` and from git.

## Annotations in SIGNOFF.toml

`SIGNOFF.toml` in the repository root maps paths to declarations:

```toml
version = 4
exclude = ["reviews/**"]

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
- **`path`** is one glob or a list, relative to the repository root. `*` stays within a folder, `**` crosses folders (`**/` also matches no folder), `?` is one character, and a backslash makes the next character literal (`\*`, `\?`, `\\`). Every other character, `[`, `]` and `!` included, is literal, and so is a leading or trailing `/` (`src/` matches no file: write `src/**`); a leading `./` is left out. `lint` warns about an annotation that matches no file, and `lint --strict` fails on it.
- **Names** (`Assisted-by`, `Reviewed-by`) take a string or a list.
- **The AI review depends on the [mode](signoff-toml.md#two-modes).** Without `[history]`, an annotation declares it too (`AI-Review`, `AI-Reviewed-by`, `AI-Review-Findings`; `annotate` writes A0 unless given `-a`), and the results are marked self-declared. With [`[history]`](history.md), an annotation never declares one, not even A0 (a configuration error): its AI review is A0, and an AI review comes from the pull request that changed the lines, or from a record file of the [review folder](history.md#the-review-folder) (`aisignoff attest results/ -a A1 --findings none --ai-reviewed-by "..."`).
- **`precedence`** decides between the annotation and git history, [below](#which-one-wins).

Write annotations by hand or with `aisignoff annotate`:

```bash
aisignoff annotate results/ -g G2 -H H1 \
    --assisted-by "Claude Opus 5.5 (Anthropic)" \
    --reviewed-by "Jane Doe"
```

Each call appends one annotation for all the paths it's given. It refuses an incomplete declaration or, with `[history]`, one below the gate's [minimum levels](levels.md#minimum-levels), and leaves `SIGNOFF.toml` unchanged if the result wouldn't be valid. Existing files are matched exactly (even with `*` in their name), a folder becomes `folder/**`, and anything else is a glob, which must be quoted and is read relative to the current directory. Paths outside the project are refused.

## Which one wins

Without `[history]`, the annotation is the file's declaration. With it, by default (`precedence = "closest"`), each line is declared by the commit that wrote it, and the annotation declares the lines whose commits declare nothing.

With `precedence = "override"` on the annotation, the annotation alone counts: such files are never resolved line by line, which suits vendored or generated code. Their AI review is A0, since an annotation can't carry one.

## What aisignoff reads

Declarations come from two places only: `SIGNOFF.toml` and git, that is commit messages, the pull request description passed to [`lint --declare-from`](ci.md#checking-the-pull-request-description), diffs and blame. Nothing in the content of a file can declare, raise or lower anything.

The files themselves are opened for three things, none of which reads a declaration: to count their lines (and to see that a file is binary), to show their text in the [folder report](report.md#the-interactive-report) with `--with-source`, and to pass `.git-blame-ignore-revs` on to git.

## Which files are checked

- **In a git repository:** tracked files plus untracked files that aren't ignored, so `.gitignore` is respected. If git can't be run there, aisignoff stops rather than ignoring `.gitignore`.
- **Outside git:** every file below the root.
- **Never:** `SIGNOFF.toml` itself, the files of the [review folder](history.md#the-review-folder), and anything that matches `exclude`.
