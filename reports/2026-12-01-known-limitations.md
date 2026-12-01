# aisignoff: known limitations and where to stop fixing

*1 December 2026, on `main` at `d36377e` (aisignoff 0.26.1). A design review of the whole codebase, not an aisignoff review: it looks for the logic that keeps producing edge cases however often it is fixed, and proposes what to restrict, document or freeze instead, so that one version can be tested for a while before 1.0.*

## Verdict

The common path is stable. Here a file or line is declared by a commit, a pull request description or a record file, and resolved through `git blame` on a plain history. The format, the levels and the review folder have held without a breaking change since 0.22; the one **Breaking** entry since, in 0.26.0, is an exit code. The reviews keep finding problems in a small number of mechanisms. Each of them depends on a heuristic or keeps two computations of the same thing in step, and in each of them a fix changes the set of cases rather than closing it. 0.26.0 fixed eight majors and introduced two new ones in the same rules.

These mechanisms won't converge by fixing. The way out is to decide now, for each one, what aisignoff promises. Then restrict what it doesn't promise (refuse it, or make it a warning), and write the rest down as known limitations. After that, a finding in these areas is a documentation matter unless it is critical.

## The evidence

- **Where the findings are.** References in the 15 review reports and the feasibility report:
    - `history.py` 79
    - `diff.py` 38
    - `cli.py` 31
    - `config.py` 25
    - `model.py` 23
    - every other module 7 or fewer
- **Topics of the 112 Fixed, Levels and Breaking entries in the changelog:**
    - merges 19
    - the review folder and record files 19
    - model names and self-checks 13
    - binary content 12
    - findings 12
    - templates 11
    - `[[commits]]` and `SIGNOFF.toml` entries 11
    - encodings 11
    - exit codes 11
- **The order of reviews** was redefined in 1.0.0rc10, 0.19.0, 0.19.1, 0.26.0 and 0.26.1.
- **Binary versus text content** has been fixed in nine releases, from 0.19.2 to 0.26.1.

New probes for this report (scratch repositories, 0.26.1):

| # | Case | Result |
|---|---|---|
| P1 | `SIGNOFF.toml` attests `f.txt` A2 `critical`; a later record file attests it A2 `none`; then `[[attestations]]` is rewritten as `[[ attestations ]]` (the same TOML) | F0 becomes **F3**, and `lint` passes. A formatting edit changes which review counts |
| P2 | A G3 function is re-indented out of an `if` block by a G0 commit (Python), with `ignore-whitespace` on, the default | The unconditional line keeps **G3 and the A2/F0 review** of the guarded version |
| P3 | G3 lines are copied into another file by a G0 commit | The copy is **G0** |
| P4 | Reviewer names against `Assisted-by: GPT Sol (OpenAI)` and `Claude Opus` | `Codex (GPT Sol)` and `Claude Opus 5.5 (Anthropic) new session` (no comma) pass as a **different model**, and so does any vendor not on the list (`Kimi K2 (Moonshot)`) |
| P5 | Self-check wordings | "reviewed its own output", "same conversation", "self review" and "Selbstprüfung" are **not** found; "the generating session was closed first" and "nothing like a self-check" **are** taken for a self-check |

## The fragile mechanisms

Each section says what the mechanism does, why it doesn't converge, and what to do. **Document** means a known limitation in the docs. **Restrict** means a code change that refuses or warns instead of guessing. **Freeze** means no further change in 1.x.

### 1. One owner per line, through `git blame`

`git blame --first-parent` gives each line the commit that last changed it, and that commit's declaration is the line's.

**What it can't express, by construction:**

- **Copying:** copied or moved code belongs to the commit that copied it. Across files it always does (P3); within a file, it does whenever git's diff sees the block as new.
- **Touching a line:** editing one character of a line makes it the editor's.
- **Removals:** deleting lines leaves no trace in the levels.
- **Whitespace:** with `ignore-whitespace` (the default), a whitespace-only change keeps the owner and the attestations, also where whitespace has meaning (P2: Python, YAML, Makefiles).
- **Ignore-revs:** a commit listed in the ignore-revs file passes its lines back to the commits before it, with their reviews, whatever it changed. There are warnings only for commits that declare levels, are merges or look like pull requests.
- **git versions:** another git version can attribute lines next to an edit differently. The contract already says so (§2.5).

None of these is a bug, and none can be fixed without a different provenance model. They are the price of using git's history as it is.

**Recommendation:** Document all six as limitations ("aisignoff records who last changed a line, not where the code came from"). Decide the `ignore-whitespace` default before 1.0, because the contract freezes defaults. Either keep it and document P2, or make the default `false` for files whose whitespace has meaning. Changing the default later is a breaking change.

### 2. Two computations of the same lines, before and after the merge

There are two ways of working out which lines are the change's:

- **After the merge:** a landed line's owner comes from `git blame`.
- **Before the merge:** for lines that haven't landed, the levels come from a separate `git diff -M --unified=0` of `HEAD` against the base, mapped onto the base's blame (`line_origins`, `changes`). `aisignoff diff` counts with a third variant of the same diff (`units=True`).

The check before the merge is only right if these computations agree. Every special case therefore has to be done the same way in all of them:

- the unit rule for binary, empty and symlink files;
- the 16 KiB probe against git's 8,000-byte one;
- files that git converts (encodings, LFS) and `-diff`/textconv attributes;
- renames: diff's similarity against blame's whole-file renames;
- whitespace (`-w`);
- the merge hint (§3).

Most of the binary, symlink, empty-file and converted-file findings came from one of these paths lagging behind another.

**Recommendation:**

- **Freeze:** no new kinds of units or content special cases in 1.x.
- **Document:** say that the check before the merge is an advisory preview, and that the landed history is what counts. For binary, converted and symlinked files, and for renames with heavy edits, the preview may differ from the result after the merge.
- **Restrict:** refuse with a clear message where the preview can't be right, instead of guessing:
    - a text file that replaced a binary one in the same change;
    - a file under a clean filter that isn't defined on this machine.
- **Cheap guard:** a test that compares the two views, run over the scenarios the probes already have (`resolve/probe_premerge.py` of the 0.25.2 review has 16). A new special case then shows up as a failing test rather than as a review finding.

### 3. Generation raised by a commit inside a merge

A commit on a pull request's branch may raise the generation of the lines it wrote above the merge's declaration. For text lines this needs a second blame of the merged side (`_hint`, `_side`, `_brought_in`). Units need a separate writer lookup (0.26.0; rewritten in 0.26.1 after the review found that renames inside and after the merge broke it). The rule also interacts with `[[commits]]` corrections, which may lower the generation, and with squash, where the hint is dropped.

**Recommendation:**

- **Freeze** the rule as it is.
- **Document** where it gives up:
    - criss-cross merges, and branches that merge the default branch into themselves;
    - a rename combined with an edit inside the branch;
    - octopus merges;
    - commits in the branch that only say `AI-Generation`.

  In these cases the merge's declaration counts.
- **Restrict** the supported merge methods to the one `merge-method` names. A repository that allows both merge and squash on GitHub gets previews that use one method's rule while the other method lands. Say so in the docs, and in `lint --declare-from` when the merge preview shows a different method than configured.

### 4. Which review counts

The findings level comes from the newest review of a line. "Newest" is a composite of:

- how new the reviewed content was (`_content_age`, with reverts counting as new as when they were replaced);
- the commit that recorded the review:
    - for record files, the commit that added them;
    - for `SIGNOFF.toml` entries, the commit that last changed the entry's **header line**, found by `git blame` of `SIGNOFF.toml` and matched to TOML entries by a regular expression;
    - for inline arrays, "0", meaning landed but unknown;
- a tie-break by file kind, path and position;
- since 0.26.0, the owner's own review, and `[[commits]]` entries with their own recording time.

P1 shows the weakest part: a formatting-only edit of `SIGNOFF.toml` makes an old review the newest and flips the findings of the lines it covers. The same happens when a person reorders entries in a way git's diff sees as a move, or when an editor rewrites line endings. Every redefinition of this rule changed the findings of existing lines.

**Recommendation:**

- **Restrict:** record AI reviews only in record files of the review folder, whose recording time is the commit that added them and can't change later (the folder is add-only).
    - `attest --signoff` for an AI review, `[[attestations]]` in `SIGNOFF.toml` with `AI-Review`, and `[[commits]]` entries with `AI-Review` would then be refused for new entries.
    - Entries that have already landed are read as they are, ordered by the commit that added them first.

  This removes the blame of `SIGNOFF.toml` from the rule, along with inline arrays and the ordering of entries against record files. Since 0.18 the policy says `SIGNOFF.toml` is for a person's reviews, so it fits the existing direction.
- **Freeze** the rest of the order of reviews as 0.26.1 has it.
- **Document** the order in one place, including that a review of older content never replaces one of newer content.

### 5. Text heuristics inside the checks

Several checks decide by words, not markup:

| Check | Heuristic | Known misses (P4, P5 and the reviews) |
|---|---|---|
| A2/A3 need a different model | word sets of names, minus a growing list of vendor, provider and tool words (`_FILLER`), plus family names | Tools and vendors that aren't listed, a missing comma, different version schemes (`GPT-6` against `GPT Sol`) |
| A self-check is A0 | English keywords with a negation list | Natural wordings in both directions, other languages |
| A bot can't be the responsible human | an author name or login ending in `[bot]` | Bot accounts without the suffix (machine users, personal access tokens) |
| Undeclared commits that look like pull requests, reverts | subject and body patterns | Other forges, custom merge messages |
| The template of version 3 | the words "its own work" / "self-check" in an A1 box | Translated or reworded templates |

The model-name list will never be complete, since new tools and providers appear every month. Each fix also makes `lint` stricter on landed history. That contradicts the promise that plain `lint` doesn't start failing a repository it accepted.

The contract makes this worse: §4.1 freezes the algorithm ("model names compared by their words without the vendor in brackets and without version numbers") as a stable rule.

**Recommendation:** the most effective single change.

- **Restrict:** apply these heuristics only at the gate, to declarations that haven't landed (`lint --declare-from`, pending lines), and only as warnings or errors for that pull request. A commit that has landed is checked against the hard rules only: levels, required names, the policy. A better heuristic then never breaks history, and the endless fix cycle on these lists stops mattering for released repositories.
- **Contract:** describe the different-model and self-check checks as best-effort aids that may recognise more names and wordings in any release. Take the algorithm out of §4.1.
- **Document:** "aisignoff can't verify who reviewed; `AI-Reviewed-by` is a declaration. The checks catch obvious mistakes, not every wrong claim."
- **Optional:** for repositories that want certainty, an allowlist of model names in `SIGNOFF.toml` (`[models]`), with the heuristics as the fallback.

### 6. The template grammar

Ticked boxes are parsed from Markdown:

- the list markers;
- bold levels;
- model boxes between the last G box and the first H box;
- `**Other:**`;
- the text after `Model…:` in an A box;
- continuation lines joined to the box above, which 0.26.0 cut at key lines;
- unticked templates next to key lines;
- the old template's A1 box;
- `Responsible person` lines.

Each fix has added a rule. The grammar is now normative in the contract, and it ties aisignoff to the wording of the organisation's template.

**Recommendation:**

- **Freeze** the grammar as 0.26.1 documents it.
- **Document** that "Key: value" lines are the canonical form for tools and agents, and that the template boxes are read as the organisation's template writes them.
- **Restrict:** changes of the template that move boxes need a template version, not a new parsing rule.

### 7. Editing TOML as text

Several commands handle `SIGNOFF.toml` as text rather than through TOML:

- `gc` deletes `SIGNOFF.toml` entries by lines, next to the TOML parser;
- the recording order of entries finds them by a header regex;
- `annotate`, `attest --signoff` and `correct` append text.

The one critical finding of all the reviews was here (0.19.1). It now fails safe: `gc` refuses a layout it can't tell apart and checks every entry it keeps.

**Recommendation:**

- **Document** that `gc` and the review order need `[[table]]` headers, one per entry. Other layouts are refused by `gc` and ordered as "landed, unknown time".
- If §4 is done, the header regex only matters to `gc`.
- **Freeze.**

### 8. The machine and the environment

The 1.0 work pinned git settings one by one:

- `indentHeuristic`, `interHunkContext`, `renameLimit` and `logOutputEncoding`;
- textconv and replace refs, grafts, and a user's `blame.ignoreRevsFile`.

It also handled locales, non-UTF-8 names and messages, special files (symlinks, FIFOs), filters, shallow clones and closed or full output streams. Each round found more: git has hundreds of settings, and file systems and encodings have their own cases.

**Recommendation:**

- **Document** a supported environment, and say that everything outside it is refused where it can be detected and best effort otherwise:
    - Linux, git 2.34 or later in a clean configuration (CI containers);
    - UTF-8 file names and commit messages;
    - regular files and symlinks only;
    - the whole history.
- **Restrict:** run git with `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1` for history reads. That replaces the list of pinned settings with one rule, so that only the repository's own `.git/config` counts. The credential and safe-directory settings that a CI needs come from the repository or the environment; check this on GitHub Actions before adopting it.

### 9. Modes that multiply the cases

Each of these modes is a further dimension that every rule above has to handle:

- **Merges:** `merge-method` (merge, squash, rebase); release branches with `--landed` (the "released" origins); the merge queue (`GITHUB_REF`).
- **Old formats:** `SIGNOFF.toml` version 3 and the old template; the V0–V3 trailers of the first policy in `badge --commits`.
- **File-level settings:** `precedence = "override"`, `exclude`, `[review] dir` elsewhere.
- **Partial history:** `require-trailers-since`, the ignore-revs file.

As far as the feasibility report records, the four repositories of the organisation that use aisignoff run `version = 4`. I haven't checked which merge methods they allow, so who uses the rebase method and release branches is for the maintainers to confirm.

**Recommendation:** before the soak version, for each of these, either commit to it in the 1.0 contract or mark it as **not covered** (best effort, may change in a minor release). My suggestion:

- **not covered:** release branches and `--landed` outside the merge queue; `merge-method = "rebase"`; the V0–V3 mapping of `badge --commits`;
- **deprecated, with a removal date in 2.0:** `SIGNOFF.toml` version 3 and the old template.

### 10. The blame cache

The cache stitches a blame that stops at a cached commit together with the cached rows of the lines older than it (`_through_cache`). The result must equal a full blame, including with `-w`, ignore-revs, merges and renames, and §2.4 of the contract promises it does. The probes have found no difference since 0.19.3, in 17 targeted states and 4 random histories, but it is a second implementation of blame's result.

**Recommendation:**

- **Cheap guard:** a CI step that runs `report --json` on aisignoff's own repository with and without the cache and compares the results.
- **Freeze** the cache.

## Proposed known limitations for the docs

A draft for a docs page, `docs/limitations.md`, for the release that is to be tested:

> **What aisignoff records.** The levels of a line are those of the commit that last changed it on the default branch (`git blame --first-parent`), not of the code's origin.
>
> - Code that is copied or moved to another file is the copying commit's.
> - A one-character edit makes a line the editor's.
> - Deleted lines leave no trace.
> - With `ignore-whitespace` (the default), a change of indentation keeps a line's levels and reviews, also where indentation has meaning.
> - Commits in the ignore-revs file pass their lines back to the commits before them.
>
> **Reviews are declarations.** aisignoff can't verify who reviewed. The different-model and self-check rules recognise common ways of naming models and sessions, not all of them; a new release may recognise more.
>
> **The check before the merge is a preview.** The result after the merge counts. For binary, empty and symlinked files, files that git converts (encodings, LFS), renames with heavy edits and complex merge histories (criss-cross merges, renames inside the branch), the preview can differ from the result after the merge. The preview follows the `merge-method` in `SIGNOFF.toml`: allow only that method on GitHub.
>
> **Which review counts** is the review of the newest content, then the one recorded last. AI reviews belong in record files of the review folder. The recording time of a `SIGNOFF.toml` entry is found from the file's history, so reformatting `SIGNOFF.toml` can change it.
>
> **Supported environment.** Linux, git 2.34 or later, the whole history (`fetch-depth: 0`), UTF-8 file names and commit messages, regular files and symlinks. Other input is refused where aisignoff can detect it, and best effort otherwise.
>
> **Not covered by the 1.0 promise:** release branches (`--landed` outside a merge queue), `merge-method = "rebase"`, the V0–V3 trailers in `badge --commits`. `SIGNOFF.toml` version 3 and its template are deprecated.

## A plan to get out of the cycle

1. **0.27.0, restrictions and docs only:**
    - review heuristics only at the gate (§5);
    - AI reviews only in record files (§4);
    - git's global and system configuration off (§8);
    - the preview-mismatch message for the merge method (§3);
    - the two cheap guards (§2, §10);
    - the limitations page;
    - the contract: §4.1 without the model-name algorithm, the "not covered" list, and the `ignore-whitespace` decision.

   These are the last level-changing changes before 1.0. They should make the rules smaller, not larger.
2. **One independent review of 0.27.0**, by a model other than the one that writes the fixes, with the limitations page as part of its brief. A finding that the page already describes is not a finding.
3. **A soak of four weeks on 0.27.x** in the four repositories that use aisignoff, with a triage rule:
    - critical findings, and wrong results in the common path (§ "Verdict"), are fixed;
    - findings in the areas above are added to the limitations page;
    - nothing that changes levels lands without a critical reason.
4. **1.0.0** when the soak ends with no **Levels** entry in the changelog.

## How this report was made

Claude Opus 5.5, in the session that also wrote 0.26.0 and 0.26.1, so this isn't independent of the code it describes.

- **Sources:** the code, the 15 review reports, the feasibility report and the changelog. It counted where findings fall and read the mechanisms behind the clusters.
- **Probes:** P1–P5 were run against 0.26.1 in scratch repositories under `/tmp`, which weren't committed.
- **Changes:** none to the code.
