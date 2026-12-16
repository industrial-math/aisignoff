# Known limitations

aisignoff records declarations and works out the levels of lines from git's history. Some things that model can't express, and some checks are best effort. This page says which, so that a repository knows what the levels mean and what they don't. A finding that this page already describes is a known limitation, not a bug. The [design report](https://github.com/industrial-math/aisignoff/blob/main/reports/2026-12-01-known-limitations.md) explains why each of these is a limit rather than something to fix.

## What a line's levels record

The levels of a line are those of the commit that last changed it on the default branch (`git blame --first-parent`), as its pull request declared them. They record who last changed a line and how that change was declared, not where the code came from.

- **Copying and moving.** Git normally gives copied lines to the copying commit. Within a file, Git’s diff determines which moved lines keep their origin. Review the copied content when its new location needs its own review. See duplicate origins below for a rename and copy in one commit.
- **Touching a line.** An edit that assigns a new blame origin can drop review credit. Review the resulting content if it needs credit again.
- **Removals.** Deleted lines have no current levels. Use `aisignoff diff --json` to see the base levels of removed lines.
- **Whitespace.** With `ignore-whitespace` (the default), a change that only changes whitespace keeps a line's owner, levels and reviews. Where indentation has meaning (Python, YAML, Makefiles), that keeps the levels of code whose meaning changed: set `ignore-whitespace = false` in `[history]` for such repositories.
- **Reformatting commits.** The commits of the ignore-revs file pass the lines they changed back to the commits before them, with their levels and reviews, whatever they changed. `lint` warns about listed commits that declare levels, are merges or look like pull requests. List only commits that reformat.
- **Only the landing commit declares.** The merge or squash commit of a pull request declares all its lines. The commits on the branch declare nothing, so a pull request declares the highest generation of anything in it. Before the merge, the check fails a branch commit that says a higher `AI-Generation` than the description.
- **A merge that skips pull requests.** The default branch must move only by the hosting service landing a pull request (a merge or squash commit onto the branch's tip), or by a commit made on its tip directly (the protected settings). If a pushed merge has the wrong first parent, it can take ownership of lines from pull requests it skips. Land through the host and protect the default branch against pushes.
- **git's line diff.** Another git version can give lines next to an edit to another commit. Pin git in CI if that matters (a container image does).

## Static declarations are self-declared

Without `[history]`, a file's levels are whatever its annotation says: nothing compares them with the commits that wrote the file, no gate checks them, and the review folder isn't read. The report, the badges and the HTML page say *self-declared*. Use `[history]` where the levels need to hold up.

## Reviews are declarations

aisignoff can't verify who reviewed, or how. `AI-Reviewed-by` and `Reviewed-by` are declarations.

- **With a gate, models are named by its ranking.** A repository with [gate](gate.md) rules names models exactly as the ranking does, with version and effort, and the check before the merge compares them by the ranking, not by their words. The effort is declared, not measured.
- **The word checks are best effort, and only at the gate.** "A self-check is A0" and "A2 and A3 need a different model" judge words: model names compared without vendors, providers, tools and version numbers, and words that name a self-check. They recognise common ways of writing these, not all of them: a model behind a tool that isn't known, another language, or a name without its comma may pass. They are checked before the merge, on what the change declares (the pull request's description, its own `self` entries, the entries a review pull request adds), not on reviews the record combines from elsewhere, and never again in history: `lint` of landed commits checks the hard rules only.
- **Bots.** A pull request opened by an account whose login ends in `[bot]` names its responsible human on a `Responsible person` line, which the check before the merge requires. Bot accounts without that suffix aren't recognised, and in history the author is taken as written.
- **A `self` entry claims every line the pull request lands in its file.** A `self` entry names a file and its content as reviewed, and once landed it covers every line its landing commit lands in that file, also lines of a stacked branch that its reviewer didn't read: the content it names is the whole file, not the part someone read. A reviewer who read only part of a change names the files they read (`attest --self PATH…`); a file without an entry has no AI review.
- **`self` checks the path and bytes.** The check compares each entry with the committed candidate. Changing mode, or replacing a regular file with a symlink whose target text has the same bytes, can leave the entry fresh. A change to another file can also alter behaviour without changing the reviewed blob. Review those effects as part of the change. Record a fresh review when the reviewed path or blob changes.
- **The commit badge is historical.** It uses the original review records in the folder active at each commit, with today's corrections, reset, exclusions, overrides and attribution. A later repair can change the current line report while the commit badge still counts the original declaration. Use the line report for coverage today.
- **A landed record without findings.** The check before the merge requires the findings (and for A2 and A3 the report) of every record entry a change adds. A record that landed without them, past the check, counts with its level, and leaves the findings of its lines as they were.
- **Restoring the same content.** Restoring the exact blob in the same file sequence restores the review while the record remains. Deletion and re-addition or a change between regular file and symbolic link starts a new sequence. A legacy record can become active when its blob first appears in its bound sequence. Content that stays only on a topic branch gives no credit after merge or squash.
- **Garbage collection uses current coverage.** `gc` preserves the current line levels. A content review with no coverage today can still matter if the same bytes return in its file sequence. Keep the record if that restoration should regain credit.
- **Ambiguous human content reviews.** When path reuse gives the same path and blob to several file sequences, the entry gives no credit and `lint` reports the ambiguity. Re-attest under an unambiguous current path or name the reviewed commit. `gc` leaves the repair to the maintainer.
- **Duplicate origins.** If one commit renames a file and creates another with identical bytes, Git may give both destinations the same origin. A commit review, including a named one or a landed `self` review, covers both when Git gives them the original commit and path. A content review follows the one rename Git pairs in the whole-tree diff. A duplicate to which Git ascribes only old origins lands no line. Review the new file’s content separately if it needs its own evidence.
- **Nested projects.** Commit reviews require origins inside the project at the target commit. A content review’s file sequence ends when the file leaves the project. If the file arrives from outside or returns later, review it in the current project.
- **Which review counts.** For the findings, the deepest reviews of the last commit that recorded one, and every review that commit or a later one recorded can add to them: record files of the review folder by the commit that added them, and the reviews one commit records at once. AI reviews go only into record files; a line's owner declares none. A deep review of a few lines anchors only those: a shallower review of the whole file clears the others.
- **A late review of older content counts as late.** Reviews are ordered by when they were recorded, not by which content they saw. A review of an older version (`attest --at`), recorded after a review of the current file at the same depth, gives its findings to the lines that older content had, although the other review saw them later. Lines changed since keep the other review. Record the review of older content first, or review the current file again.

## The check before the merge is a preview

- **Binding inputs.** Fetch the actual target and topic independently. The topic must contain the target and the checkout must have clean tracked inputs. A designated preview needs those as its two parents, in target/topic order, and the same tree as the topic. A refusal calls for a sync, clean checkout or fresh preview. A topic alone can have a different first-parent history.
- **Preview attribution.** Git's diff and blame may pair heavily edited renames differently. Binary files, empty files and symbolic links count as units. Ticked boxes use the landing commit's author after landing. Read the landed report for the final lines and names.
- **Merge and squash.** With the same first parent, tree and declaration, both methods assign the same line levels at landing. A later commit-targeted review needs the actual landing hash. After a squash, replay the remaining work of a stack onto the target so its older branch commits do not remain in the change under check.
- **Working estimates and clean filters.** Reports and `diff` can include uncommitted content. Git reads that content with the repository's configuration. A conversion defined only in user or system configuration, including a default Git LFS installation, does not apply. Commit the candidate and check the committed bytes.

## Supported environment

- Linux, git 2.34 or later, and the whole history of the default branch (`fetch-depth: 0`). In a shallow clone, the commands that work out lines stop with exit code `2`.
- UTF-8 file names and commit messages. Other bytes are shown as escapes, and some commands refuse them.
- Index flags such as `assume-unchanged` and `skip-worktree` are unsupported. Clear them before checking because Git may report a changed path as clean.
- A record file that can't be read (invalid TOML or an unknown key) stops commands that read today's record files, even when `ai-reviews-since` resets it. The check allows a pull request that deletes it. The historical badge skips unreadable original record files.
- Regular files and symbolic links. `SIGNOFF.toml`, the review folder and its record files, and the ignore-revs file must not be symbolic links.
- The TOML version follows the Python. `SIGNOFF.toml`, the record files and the gate files are read with Python's `tomllib`, which reads TOML 1.0 up to CPython 3.14 and TOML 1.1 from 3.15: the `\x` and `\e` escapes in basic strings, newlines and a trailing comma in inline tables, and times without seconds. A file that uses them is read under 3.15 and later and is invalid TOML (exit code `2`) under an earlier Python. TOML 1.0 is the recommended form, which every supported Python reads alike; use what 1.1 adds only where every run of aisignoff is on CPython 3.15 or later.
- git runs without the user's and the system's configuration. Only the repository's own configuration counts, and aisignoff overrides the settings that would change the levels.

Other input is refused where aisignoff can detect it, and best effort otherwise.

## Commits with an old template

The AI review a landed commit message declared before 0.37 (an `AI-Review` line or the A boxes of the template) isn't read: those lines are A0 until a record file covers them. Record them anew with [`aisignoff attest`](commands.md#attest) or use the [migration script from v0.51.0](https://github.com/industrial-math/aisignoff/blob/v0.51.0/examples/migrate-ai-reviews.py) and [check the resulting findings](migrating.md#to-037).

- Historical `SIGNOFF.toml` that cannot be parsed stops review-history reconstruction. A maintainer can supply the actual folder after the affected commit with `[history] review-dir-at`; a wrong folder can change review dates, findings and resets. It cannot repair a current configuration, record file or missing Git object.
