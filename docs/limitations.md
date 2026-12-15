# Known limitations

aisignoff records declarations and works out the levels of lines from git's history. Some things that model can't express, and some checks are best effort. This page says which, so that a repository knows what the levels mean and what they don't. A finding that this page already describes is a known limitation, not a bug. The [design report](https://github.com/industrial-math/aisignoff/blob/main/reports/2026-12-01-known-limitations.md) explains why each of these is a limit rather than something to fix.

## What a line's levels record

The levels of a line are those of the commit that last changed it on the default branch (`git blame --first-parent`), as its pull request declared them. They record who last changed a line and how that change was declared, not where the code came from.

- **Copying and moving.** Code copied or moved to another file belongs to the commit that copied it, with that commit's levels: AI-written code copied by a person's commit shows that commit's generation. Within a file, git's diff decides whether a moved block is new.
- **Touching a line.** Editing one character of a line makes it the editor's, with the editor's levels and no review until a review covers it again (F-).
- **Removals.** Deleting lines leaves no trace in the levels.
- **Whitespace.** With `ignore-whitespace` (the default), a change that only changes whitespace keeps a line's owner, levels and reviews. Where indentation has meaning (Python, YAML, Makefiles), that keeps the levels of code whose meaning changed: set `ignore-whitespace = false` in `[history]` for such repositories.
- **Reformatting commits.** The commits of the ignore-revs file pass the lines they changed back to the commits before them, with their levels and reviews, whatever they changed. `lint` warns about listed commits that declare levels, are merges or look like pull requests. List only commits that reformat.
- **Only the landing commit declares.** The merge or squash commit of a pull request declares all its lines. The commits on the branch declare nothing, so a pull request declares the highest generation of anything in it. Before the merge, the check fails a branch commit that says a higher `AI-Generation` than the description.
- **A merge that skips pull requests.** The default branch must move only by the hosting service landing a pull request (a merge or squash commit onto the branch's tip), or by a commit made on its tip directly (the protected settings). A merge pushed from a clone, whose first parent isn't the branch's previous tip, gives the lines of the pull requests it skips to itself, with the levels it declares (none: G0 H0 A0 F-). aisignoff doesn't detect it and doesn't support it: let the hosting service do the merge, and protect the default branch against pushes.
- **git's line diff.** Another git version can give lines next to an edit to another commit. Pin git in CI if that matters (a container image does).

## Static declarations are self-declared

Without `[history]`, a file's levels are whatever its annotation says: nothing compares them with the commits that wrote the file, no gate checks them, and the review folder isn't read. The report, the badges and the HTML page say *self-declared*. Use `[history]` where the levels need to hold up.

## Reviews are declarations

aisignoff can't verify who reviewed, or how. `AI-Reviewed-by` and `Reviewed-by` are declarations.

- **With a gate, models are named by its ranking.** A repository with [gate](gate.md) rules names models exactly as the ranking does, with version and effort, and the check before the merge compares them by the ranking, not by their words. The effort is declared, not measured.
- **The word checks are best effort, and only at the gate.** "A self-check is A0" and "A2 and A3 need a different model" judge words: model names compared without vendors, providers, tools and version numbers, and words that name a self-check. They recognise common ways of writing these, not all of them: a model behind a tool that isn't known, another language, or a name without its comma may pass. They are checked before the merge, on what the change declares (the pull request's description, its own `self` entries, the entries a review pull request adds), not on reviews the record combines from elsewhere, and never again in history: `lint` of landed commits checks the hard rules only.
- **Bots.** A pull request opened by an account whose login ends in `[bot]` names its responsible human on a `Responsible person` line, which the check before the merge requires. Bot accounts without that suffix aren't recognised, and in history the author is taken as written.
- **A `self` entry claims every line the pull request lands in its file.** A `self` entry names a file and its content as reviewed, and once landed it covers every line its landing commit lands in that file, also lines of a stacked branch that its reviewer didn't read: the content it names is the whole file, not the part someone read. A reviewer who read only part of a change names the files they read (`attest --self PATH…`); a file without an entry has no AI review.
- **The comparison is of files, before the merge.** The check compares a new `self` entry with one committed file at a time after the topic has taken in the current target. Changes to another file can affect what the reviewed code does without changing its blob. The spot check cannot certify what a reviewer read. A changed path or blob needs a fresh review.
- **Preview attribution.** Use a clean CI checkout with the independently fetched target and topic to verify the merge preview. A topic checked on its own can have a different first-parent history, and working estimates can reflect uncommitted inputs. The landed result is authoritative. A change merged past the check lands the claims as recorded.
- **The commit badge is historical.** It uses the original review records in the folder active at each commit, with today's corrections, reset, exclusions, overrides and attribution. A later repair or `gc` can change which current lines have reviews while the commit badge still counts the original declaration.
- **A landed record without findings.** The check before the merge requires the findings (and for A2 and A3 the report) of every record entry a change adds. A record that landed without them, past the check, counts with its level, and leaves the findings of its lines as they were.
- **Restoring the same content.** Restoring the exact blob in the same file sequence restores the review while the record remains. Deletion and re-addition or a change between regular file and symbolic link starts a new sequence. A legacy record can become active when its blob first appears in its bound sequence. Content that stays only on a topic branch gives no credit after merge or squash.
- **Duplicate origins.** If one commit renames a file and creates another with identical bytes, Git may give both destinations the same origin. A commit review, including a named one or a landed `self` review, covers both when Git gives them the original commit and path. A content review follows the one rename Git pairs in the whole-tree diff. A duplicate to which Git ascribes only old origins lands no line.
- **Which review counts.** For the findings, the deepest reviews of the last commit that recorded one, and every review that commit or a later one recorded can add to them: record files of the review folder by the commit that added them, and the reviews one commit records at once. AI reviews go only into record files; a line's owner declares none. A deep review of a few lines anchors only those: a shallower review of the whole file clears the others.
- **A late review of older content counts as late.** Reviews are ordered by when they were recorded, not by which content they saw. A review of an older version (`attest --at`), recorded after a review of the current file at the same depth, gives its findings to the lines that older content had, although the other review saw them later. Lines changed since keep the other review. Record the review of older content first, or review the current file again.

## The check before the merge is a preview

The result after the merge counts. The check before the merge works out the same lines from a diff against the default branch, and these cases can differ from the result after the merge:

- binary and empty files and symbolic links (one unit each), and files that git converts (`working-tree-encoding`, Git LFS);
- renames with heavy edits, which git's diff and `git blame` may pair differently;
- content that isn't committed yet is read as git would store it with the repository's own configuration: a clean filter or line-ending setting that only the user's or the system's configuration defines (as `git lfs install` writes it by default) is not applied, so a review recorded for such a file may not cover the committed content, which is the safe way round.

## Supported environment

- Linux, git 2.34 or later, and the whole history of the default branch (`fetch-depth: 0`). In a shallow clone, the commands that work out lines stop with exit code `2`.
- UTF-8 file names and commit messages. Other bytes are shown as escapes, and some commands refuse them.
- Uncommitted changes are read from the work tree, for the levels a preview shows. The check before the merge reads the rest from the commits: the record files of the review folder, what the change does to that folder and to the gate file, and the report of an A2 or A3 review a change adds. A record file that isn't committed, also one that can't be read, doesn't count there; a note says so. Index flags such as `assume-unchanged` and `skip-worktree` aren't supported: git calls such a file unchanged, while aisignoff counts its edits.
- A record file that can't be read (invalid TOML or an unknown key) stops commands that read today's record files, even when `ai-reviews-since` resets it. The check allows a pull request that deletes it. The historical badge skips unreadable original record files.
- Regular files and symbolic links. `SIGNOFF.toml`, the review folder and its record files, and the ignore-revs file must not be symbolic links.
- The TOML version follows the Python. `SIGNOFF.toml`, the record files and the gate files are read with Python's `tomllib`, which reads TOML 1.0 up to CPython 3.14 and TOML 1.1 from 3.15: the `\x` and `\e` escapes in basic strings, newlines and a trailing comma in inline tables, and times without seconds. A file that uses them is read under 3.15 and later and is invalid TOML (exit code `2`) under an earlier Python. TOML 1.0 is the recommended form, which every supported Python reads alike; use what 1.1 adds only where every run of aisignoff is on CPython 3.15 or later.
- git runs without the user's and the system's configuration. Only the repository's own configuration counts, and aisignoff overrides the settings that would change the levels.

Other input is refused where aisignoff can detect it, and best effort otherwise.

## Commits with an old template

The AI review a landed commit message declared before 0.37 (an `AI-Review` line or the A boxes of the template) isn't read: those lines are A0 until a record file covers them. [To 0.37](migrating.md#to-037) says how to record them once.
