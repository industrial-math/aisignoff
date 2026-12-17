# Annotations and static mode

`SIGNOFF.toml` declares files by path, with **annotations**. What an annotation means depends on the mode:

| | History mode (`[history]`) | Static mode (no `[history]`) |
|---|---|---|
| A line's levels | its owner's: the commit that last changed it ([How a line gets its levels](history.md)) | its file's annotation, all three levels |
| Annotations | the declaration of lines whose commit declares nothing; generation and human review only | the declaration, AI review included |
| AI reviews | the record files of the [review folder](reviews.md) | in the annotation (`annotate -a`) |
| `[[commits]]`, `[[attestations]]`, `attest`, `correct` | available | a configuration error, refused |
| The [gate](gate.md) | on | off. `check-pr` still checks the description and the file declarations |
| Results | worked out from git's history | marked *self-declared* in the report, the badges and `--json` (`"mode": "static"`) |

The two don't mix: a repository lets its history declare its lines, or declares its files by hand. History mode is the one for code developed through pull requests. Static mode suits a repository that declares little and has no review workflow, such as a folder of results or a paper; nothing checks its declarations against what happened.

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
- **`path`** is one glob or a list, relative to the repository root. `*` stays within a folder, `**` crosses folders (`**/` also matches no folder), `?` is one character, and a backslash makes the next character literal (`\*`, `\?`, `\\`). Every other character, `[`, `]` and `!` included, is literal, and so is a leading or trailing `/` (`src/` matches no file: write `src/**`); one leading `./` is left out. The glob has to match the whole path, with its case. So `**/x.py` and `./**/x.py` match `x.py` in the root, and `/x.py` and `X.py` don't. `lint` warns about an annotation that matches no file, and `lint --strict` fails on it.
- **Names** (`Assisted-by`, `Reviewed-by`) take a string or a list.
- **The AI review:** in history mode an annotation never gives one (a configuration error): its AI review is A0. In static mode it gives all three levels, `AI-Review` included.

Write annotations by hand or with `aisignoff annotate`:

```bash
aisignoff annotate results/ -g G2 -H H1 \
    --assisted-by "Claude Opus 5.5 (Anthropic)" \
    --reviewed-by "Jane Doe"
```

Each call appends one annotation for all the paths it's given. It refuses an incomplete declaration or, in history mode, one below the gate's [minimum levels](gate.md#minimum-levels), and leaves `SIGNOFF.toml` unchanged if the result wouldn't be valid. Existing files are matched exactly (even with `*` in their name), a folder becomes `folder/**`, and anything else is a glob, which must be quoted and is read relative to the current directory. In static mode, `-a` with `--ai-reviewed-by` and `--findings` declares the AI review; without it, `annotate` writes `AI-Review = "A0"`.

## `precedence = "override"`

In history mode, by default (`precedence = "closest"`), each line is declared by the commit that wrote it, and the annotation declares the lines whose commits declare nothing. With `precedence = "override"` on an annotation, the annotation alone counts: its files are never resolved line by line, which suits vendored or generated code. Their AI review is A0, and their reviews and findings are set aside: attestations of them don't count. Changing which files an override covers is a [protected change](protection.md).

## Which files are checked

For the commands that read the checkout:

- **In a git repository:** tracked files plus untracked files that aren't ignored, so `.gitignore` is respected. If git can't be run there, aisignoff stops rather than ignoring `.gitignore`.
- **Outside git:** every file below the root.
- **In [`check-pr`](commands.md#check-pr):** the files and symbolic links of the committed candidate.
- **Never:** `SIGNOFF.toml` itself, the files of the [review folder](reviews.md#the-review-folder), and anything that matches `exclude`.

aisignoff never reads a declaration from the content of a file: declarations come from `SIGNOFF.toml`, the review folder and git. Files are opened only to count their lines (and to see that one is binary), to show their text in the [folder report](report.md#the-interactive-report) with `--with-source`, and to pass `.git-blame-ignore-revs` on to git.
