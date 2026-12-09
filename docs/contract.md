# The 1.0 contract

!!! warning "Draft"
    This is the draft of what aisignoff 1.0.0 will promise. It is not in force yet: aisignoff is still at 0.x, and 0.x releases may still break any of it ([Compatibility](compatibility.md)). The decisions are listed [at the end](#decisions).

This page says exactly what every 1.x release keeps: what a repository, a workflow or a script can rely on when it raises its pin from 1.x to a later 1.y. [Compatibility](compatibility.md) is the short version for readers; where the two differ, this page counts.

**The record and the gate.** This page freezes the record: `lint` of what has landed, with its fixed keys and hard rules, and the results that depend only on history. The [gate](gate.md), the check before the merge with the rules a repository and its organisation configure (the ranking of models, the rules by path), is covered here only as far as its commands and options go, and its file format by its `version`: its rules may be extended in any release, since they never apply to what has landed.

The words **must**, **must not**, **may** and **will** are used as in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119): "aisignoff will" is a promise of every 1.x release, "a repository must" is a condition for that promise.

## 1. Versions

1. **Semantic versioning.** From 1.0.0, aisignoff follows [semantic versioning 2.0.0](https://semver.org). A minor release (1.1.0) may add, a patch release (1.0.1) only fixes. Anything this page calls stable changes only in a major release (2.0.0).
2. **A breaking change** is any change that makes a repository, a workflow or a script that followed this page fail, pass or report differently, except the changes listed under [Not covered](#10-not-covered) and [fixes](#3-fixes-that-change-levels).
3. **Deprecation.** Before 2.0 removes or changes something stable, a 1.x release must deprecate it, at least six months before 2.0.0 and with at least one more 1.x minor release after the one that deprecates it: the docs and the changelog say so and name the replacement, and where aisignoff can see the use, it warns. A deprecated feature keeps working until 2.0.
4. **The changelog** (`docs/changelog.md`) names every change in one of these sections: **Breaking** (major releases only), **Levels** (a fix that changes the levels of existing lines, see below), **Deprecated**, **Added**, **Fixed**, **Changed** (for what this page doesn't cover).
5. **Pins.** The promises hold for any 1.x, also under a version range. Exact pins (`aisignoff==1.2.3`), raised on purpose, are recommended for CI, since a release under **Levels** may change results ([3](#3-fixes-that-change-levels)). aisignoff never changes a result because a newer release exists.
6. **Maintenance.** The newest 1.x release gets the fixes; a release doesn't backport them to older 1.y. CI tests every supported CPython version, the lowest supported git (2.34) and the git of GitHub's current Ubuntu runner image ([8](#8-environment)).

## 2. What a result depends on

A result is the levels, names and findings of each file and line, the problems `lint` reports, and the `--json` and badge output.

1. **Inputs.** A result depends only on:
    - the commit `HEAD` is at, the commit the default branch is at, and the revisions that options name (`--base`, `--since`);
    - which files are tracked (git's index, for which files count; index flags such as `assume-unchanged` and `skip-worktree` aren't supported), and the bytes and types (file, symbolic link) of the files of the working tree that git doesn't ignore;
    - `SIGNOFF.toml` and the record files of the review folder;
    - the commits, trees and blobs of the repository ([`default-branch`](signoff-toml.md#history) names the default branch);
    - the repository's own git configuration and attributes (`.git/config`, `.git/info/attributes`, `.git/info/exclude`, `.gitattributes`, `.gitignore`), as far as they decide how git reads content that isn't committed yet (`core.autocrlf`, `text`, `eol`) and which files it ignores; `core.excludesFile` is never read, since its default is a personal file;
    - the options of the command, and the environment variables of [section 8](#8-environment);
    - the description given with `--declare-from`.
These inputs make the *record* (the levels of landed lines, and `lint` of them). The check before the merge also reads the gate's rules: the repository's `.github/aisignoff-gate.toml` and the organisation's default ([The gate](gate.md)), so also on what GitHub answers when the default is fetched.
2. **Not inputs.** It doesn't depend on the user's or the system's git configuration (also not the personal ignore and attributes files, `core.excludesFile` and `core.attributesFile`), on variables that point git at another repository, index or attribute source (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_ATTR_SOURCE` and the like, which aisignoff clears), on `git replace` refs, on `.gitattributes` diff drivers and text conversion, on the blame cache, on the time, the locale, the number of processors, or the order in which the file system lists files. git runs without the user's and the system's configuration (`GIT_CONFIG_GLOBAL`, `GIT_CONFIG_NOSYSTEM`, and none from the environment), so only the repository's own configuration counts; aisignoff pins `diff.indentHeuristic`, `diff.interHunkContext`, `diff.renameLimit` and `i18n.logOutputEncoding` over it, clears `blame.ignoreRevsFile`, turns grafts off, runs `git blame` with `--no-textconv`, sets `GIT_NO_REPLACE_OBJECTS=1` and leaves `GIT_DIFF_OPTS` out of git's environment. The user's `safe.directory` is passed on. Its output is UTF-8 whatever the locale, with a name or message in another encoding written as an escape. A commit's content is read as it is stored; content that isn't committed yet is read as git would store it with the repository's own configuration, through its clean filters and line-ending conversion: a filter or line-ending setting that only the user's or the system's configuration defines (as `git lfs install` writes it by default) is not applied.
3. **git.** aisignoff needs git 2.34 or later (Ubuntu 22.04's) to read history, and it reads history only through git ([D5](#decisions)). Wherever it reads history (with `[history]`: `lint`, `report`, `badge`, `gc`, `attest`, `correct`; and `diff`), it checks git's version first and stops with exit code `2` below it. Commands that don't read history, such as file-level `lint`, run with any git.
4. **Same input, same result.** The record, the levels of landed lines and `lint` of them, is reproducible: two runs of the same aisignoff release and git version, with the same inputs, give the same result, whatever the machine. The cache changes only how long a run takes.
5. **git versions.** git's line diff can change between git releases, and then so can the owner of a line next to an edit. A change of git version is not a change of aisignoff; pin git in CI if that matters to you (a container image does). The cache key includes the git version, so a CI cache written by another git isn't mixed in.
6. **The preview.** The levels of lines that haven't landed, declared by a description with `--declare-from`, are what the merge or squash commit will give them when it lands with that description, onto the same base, with the same tree. The landed result is authoritative. They can differ where git pairs lines or files differently once the change is a commit: renames with heavy edits, files git converts (`working-tree-encoding`, Git LFS), binary and empty files and symbolic links (one unit each), and content not committed yet under a clean filter or line-ending setting that only the user's or the system's configuration defines (the repository's own configuration is applied, [2.2](#2-what-a-result-depends-on)); and where what lands differs from what was checked: a merge commit's author is whoever merged it, which names the human review of a ticked template, and a review of content that only the branch had covers no line after a squash ([known limitations](limitations.md)). Merge and squash give the same levels when they land the same tree with the same description and the same reviews apply.

## 3. Fixes that change levels

aisignoff works out every line from the whole history on each run. A fix of how a line is resolved therefore changes the levels of existing lines when you upgrade. That is allowed in a minor or patch release only when:

1. the behaviour before contradicted the baseline (below), or decided a case that the baseline expressly leaves open (it says so, as for best-effort checks, or names it among the [known limitations](limitations.md)); a fix that makes plain `lint` fail where it passed must correct the acceptance of an input the baseline rejects;
2. the changelog lists the fix under **Levels**: the rule it follows, which inputs it affects, and the results before and after;
3. the fix changes no result that the baseline decides correctly.

This holds for every result: a level, a name, a finding, and whether plain `lint` passes ([10](#10-not-covered)).

**The baseline** is this page, the pages it names as normative ([section 5](#5-how-a-line-is-resolved)), and the conformance corpus, as published with 1.0.0. The pages that other sections name "as of 1.0.0" belong to it for what they are named for: the level tables of [Levels and findings](levels.md) ([4.1](#41-levels-and-names)), the [`SIGNOFF.toml` reference](signoff-toml.md) ([4.2](#42-signofftoml)), the [command reference](commands.md) ([6.1](#61-commands-and-options)) and the JSON keys of [Report](report.md#json-output) ([6.3](#63-json-output-format-1)). Where such a page and the code differ, a release corrects whichever contradicts the rest of the baseline, under **Fixed** (under **Levels** when a result of [section 2](#2-what-a-result-depends-on) changes). Where they and a summary or a later page differ, the baseline counts. A rule added later only by a case of the corpus isn't part of it: a case added in 1.x illustrates a guarantee the baseline already gives, and a new obligation comes only with a new `requires-aisignoff` opt-in ([4.2](#42-signofftoml)) or 2.0.

**The conformance corpus.** [`tests/conformance/`](https://github.com/industrial-math/aisignoff/tree/main/tests/conformance) holds small histories, each built from a case file, with the levels and findings every line must get and `lint`'s exit code, before and after the merge, landed as a merge commit, and where the case says so also as a squash commit, with and without the blame cache. They are worked examples of section 5, and as binding as it: every 1.x release gives their results, and its test suite runs them. The rules of section 5 prevail over a case: a case whose expected result contradicts them is a bug of the corpus, corrected by a fix under the three conditions above, with the case's change listed under **Levels**. Every other change of an expected result is a change of levels for 2.0. Adding a case is free: it pins a result that 1.x already gives. A case binds exactly what its file asserts: the levels and findings of each line it lists, the reviewers where it lists them, `lint`'s exit code, before the merge where it has a preview step, landed both ways where it says so, and always with and without a blame cache carried forward from commit to commit. It binds them for the git versions CI tests (the lowest supported and GitHub's current runner image); its histories avoid edits whose owner git's line diff could place differently ([2.5](#2-what-a-result-depends-on)). The corpus decides only what its cases assert; elsewhere the rules of section 5 decide. The rest of the test suite pins no promise.

## 4. Declarations

### 4.1 Levels and names

The vocabulary is fixed for 1.x. Its meanings are the definitions of the levels on [Levels and findings](levels.md) as published with 1.0.0 (the level tables and their terms); the examples, the tier guideline and the advice on review reports there are guidance, which may change. A repository's or an organisation's own guidelines may ask for more (which reviews, which models), through the gate or their own rules, but never change what a level means; a meaning that changes needs aisignoff 2.0 and a new `SIGNOFF.toml` version.

**What the record proves.** A level is a declaration, and the record shows what was declared and how it resolves. aisignoff checks that declarations are complete and follow the rules; it can't verify who reviewed, how independently, or that a linked report still holds what it held. That rests with the repository's controls: who may push, who must approve changes to `SIGNOFF.toml` and the gate file, and where reports are kept. Results assume that the repository's objects, its configuration and the blame cache are trusted.

| What | Stable values |
|---|---|
| Axes and their keys | `AI-Generation`, `Human-Review`, `AI-Review` |
| Levels | `G0`–`G3`, `H0`–`H3`, `A0`–`A3` (upper case). There is no placeholder: a level is valid, invalid or missing |
| Names keys | `Assisted-by`, `Reviewed-by`, `AI-Reviewed-by` |
| Findings key and values | `AI-Review-Findings`: `none`, `trivial`, `minor`, `major`, `critical` |
| Findings levels (shown, never declared) | `F-`, `F0`–`F3` |

These rules of [What a valid declaration needs](levels.md#what-a-valid-declaration-needs) are stable: which names each level needs or forbids, and that the review levels are cumulative. They are the only rules `lint` applies to declarations that have landed. Minimum levels are the gate's `[[review]]` rules, and never fail what has landed; `SIGNOFF.toml` has none.

"A self-check is A0" and "A2 and A3 need a different model" are checked only at the gate: for a pull request description before the merge, the lines of a change that hasn't landed, and the commands that write a declaration. They judge words (model names and how a review is described), so they are best effort: a release may recognise more names and wordings, and that may make the check of a new pull request stricter, never `lint` of history. The [model tiers](gate.md#model-tiers-as-a-guideline) are guidance; a repository's [gate](gate.md) makes its own ranking binding before the merge. Neither is part of this contract. A name that carries a tuning in square brackets (`Claude Opus 6 (Anthropic) [effort=high]`) is one name to `lint`, as any other text.

### 4.2 `SIGNOFF.toml`

1. **Format.** 1.x reads and writes `version = 4`, as the [SIGNOFF.toml reference](signoff-toml.md) of 1.0.0 describes it. An earlier version (`1` to `3`) is a configuration error (exit code `2`). A file valid under 1.0 stays valid under every 1.x and means the same.
2. **A newer file.** `version = 5` or higher is a configuration error (exit code `2`) that says the file needs a newer aisignoff. A new version of the format comes only with 2.0.
3. **Keys.** The keys of 1.0 are the keys of 1.x: they are integral to a declaration, so they don't change ([D2](#decisions)). Every key must be understood: a key that a release doesn't know is a configuration error (exit code `2`) that says it is a typo or a key of a newer aisignoff, wherever it is. Should a 1.x release add a key or a value (such as a new value of `undeclared`), or a feature of record files or of the message grammar, it is one a repository opts into, and that repository sets `requires-aisignoff = "1.y"`, which every 1.x reads first and names instead of the unknown key. Every key, default and meaning of 1.0 stays supported.
4. **Defaults.** The default of an existing key doesn't change in 1.x.
5. **What aisignoff writes** (`init`, `annotate`, `attest`, `correct`, `gc`): the entries it writes and deletes mean what the commands' reference says. The layout, order and comments of the text it writes are not covered. `gc` deletes only entries that cover no line, and leaves the file as it is when it can't tell the entries apart.
6. **The AI axis follows the mode** ([4.5](#45-static-mode-and-history-mode)). With `[history]`, `SIGNOFF.toml` never declares an AI review, not even `A0`: `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` in any of its tables (`[[annotations]]`, `[[commits]]`, `[[attestations]]`) are a configuration error (exit code `2`), and the commands that write it refuse them. Its AI axis is then `A0`: the AI review of an annotation is `A0`, a `[[commits]]` entry gives generation and human review only, and an `[[attestations]]` entry gives a person's review only. An AI review comes only from the record files of the review folder ([4.4](#44-the-review-folder)), as a person's review never comes from a record file; a commit message or a pull request description declares none ([4.3](#43-commit-messages-and-pull-request-descriptions)). Without `[history]`, an annotation declares all three levels, the AI review included.
7. **Full hashes.** A commit that `SIGNOFF.toml`, a record file or the ignore-revs file stores is named by its full hash (40 hex digits, or 64 in a SHA-256 repository): `commit` of `[[commits]]` and `[[attestations]]`, `require-trailers-since` and `ai-reviews-since`. An abbreviation is a configuration error (exit code `2`) whose message says how to get the full hash, so that what a hash names never depends on the other objects of a clone. Options on the command line take whatever git resolves, and the commands write the full hash.

### 4.3 Commit messages and pull request descriptions

A commit message, or a pull request description read as the message of its merge or squash commit, declares the **generation** and the **human review** with **key lines** or with the **boxes of a template**; its AI review is `A0`, as an annotation's is, and the record files of the review folder raise it ([4.4](#44-the-review-folder)). The grammar below is normative. A message that doesn't use it declares nothing. A 1.x release may add warnings for text that looks like a declaration but isn't one (as there is one today for the AI reviews that landed messages name); it may not start reading such text as a declaration. A structured form a later release adds is marked as such in the message, and a repository that opts into it ([4.2.3](#42-signofftoml)) names the first commit it applies from, so that every unmarked message, and every message before that commit, keeps this grammar.

**Input.** A commit message is its body: everything after its first line. A pull request description given with `--declare-from` is read whole, as the body of the commit that will land it (its title becomes the subject). Lines break at a line feed only; a carriage return before it is left out, and a lone carriage return breaks no line. The text is UTF-8.

**Text that doesn't count.** The subject line, code blocks and HTML comments. What counts is what a reader sees as ordinary text on GitHub: these rules follow CommonMark 0.31 for fenced code blocks, indented code lines, inline code and comments, and differ from it only where noted.

- A fence opens on a line that starts with at most three spaces, then three or more backticks or tildes. A tab or any other whitespace before them makes it no fence. A backtick fence whose rest of the line holds a backtick is inline code, not a fence. It closes on a line that starts with at most three spaces, then the same character, at least as many, and nothing after them but spaces and tabs. The fences and the lines in between don't count.
- A line indented by four columns or more of spaces and tabs (a tab reaches the next tab stop of four) is a line of code and doesn't count: no key line, box or `Responsible person` line is read on it. Unlike CommonMark, this holds also where such a line would continue a paragraph or a list item: the code doesn't read lists, quotes or lazy continuation lines. A line of spaces and tabs only is blank.
- A comment opens at `<!--` anywhere on a line, except inside inline code (a run of backticks up to the next run of the same length) that starts before it. `<!-->` and `<!--->` are complete, empty comments; any other comment closes at the next `-->`, wherever it is, also between backticks (a comment holds no inline code). What it holds doesn't count; on its line, it is replaced by a space, so that the text around it never joins into a key, and a key right after a comment isn't at the start of its line. Whether a line opens a fence is decided before its comments are removed, so the text after a `-->` opens none. Unlike CommonMark, this is one rule for a comment at the start of a line and one within it.
- A fence or comment that is never closed hides everything after it, to the end of the message, as GitHub shows a fence and a comment that opens at the start of a line.

**Key lines.**

- A key line starts at the beginning of a line, with no whitespace, bullet or emphasis before the key, and has the form `Key: value`, with no space before the colon; the space after it is optional. It may be anywhere in the body, not only in git's trailer block.
- Keys are matched without regard to case. Level values are matched exactly: `G3` is a level, `g3` (or any other value, such as `TODO`) is an invalid level, which is an error.
- An empty level (`Human-Review:`) declares nothing: the level is missing.
- Names keys may be repeated, and each line is one name, commas included. Repeated names count once.
- The same level key given twice with the same value counts once; with different values it is an error.
- An axis counts when its level is given: a names line on its own declares nothing.
- The keys are `AI-Generation`, `Assisted-by`, `Human-Review` and `Reviewed-by`. Lines with other keys are ignored, `AI-Review`, `AI-Reviewed-by` and `AI-Review-Findings` among them: in a landed message they are never read (`lint` notes how many commits name an AI review that way). Before the merge, an `AI-Review` line with a level other than `A0`, a filled-in `AI-Reviewed-by` line or a filled-in `AI-Review-Findings` line (also in the looser form a template writes it: after a bullet or emphasis, in any case) is an error of the description that says where an AI review goes ([4.4](#44-the-review-folder)); `AI-Review: A0` is ignored.
- An empty level line next to one of the same key with a level is ignored.

**Template boxes** (the [pull request template](history.md#pull-request-descriptions) that `aisignoff template` writes is one; the grammar doesn't depend on its wording):

- A box is a line that starts, after at most three spaces (four are a line of code), with `-` or `*`, whitespace, `[ ]`, `[x]` or `[X]`, and whitespace. Other list markers (`+`, numbers) aren't boxes.
- A box's text goes on in the lines right below it, up to a line that starts, after at most three spaces, a block of its own: a heading (`#` to `######`, then a space, a tab or the end of the line), a list item (`-`, `*` or `+`, or digits and `.` or `)`, then a space or a tab), a quote (`>`) or a thematic break (three or more of one of `-`, `*`, `_`, with spaces or tabs between them and nothing else); or up to a blank line, a fence, a line of code, a key line or an `AI-Review-Findings` line. A line that only starts with such a character, such as `**GPT-6** (OpenAI)` or `#7`, goes on with the box. A model box is read from its own line.
- A **level box** has the level in bold as the first thing after the box: `**G2**`, `**H1**`. A box with `**A0**` to `**A3**` (the AI review of an older template) is a level box that declares nothing: in a landed message it is never read; before the merge, a ticked A1, A2 or A3 box is an error of the description, and an A0 box, ticked or not, is ignored.
- **Generation:** exactly one ticked G box; two are an error. G boxes that are there with none ticked declare nothing: the generation is missing.
- **Assisted-by:** the ticked boxes between the last G box and the first H box whose bold text has no colon, written `**Name** (Vendor)`, and the text after a ticked `**Other:**`.
- **Human review:** the highest ticked H box; the boxes below it don't matter, since the levels build on each other. H boxes with none ticked declare nothing: the human review is missing. The name is the commit's author, or before the merge `lint --author`, or the login of a line `Responsible person: @login` in a pull request opened by an account whose login ends in `[bot]`, and in a landed commit whose author's name ends in `[bot]`. Before the merge, a pull request opened by a bot without that line is an error; in history, the author is taken as written (a bot is recognised by its name, which `lint` doesn't judge in history, [4.1](#41-levels-and-names)).
- Level lines (`AI-Generation`, `Human-Review`) next to ticked G or H boxes: an axis that both forms give, with a different level or different names, is an error of that axis (the names of the boxes' human review are the author's, so a `Reviewed-by` line that names someone else differs). An axis they give alike, or that only one of them gives, is declared. A `[[commits]]` entry settles the axes it gives, each on its own. Key lines next to level boxes of which none is ticked declare on their own. A names line (`Assisted-by`, `Reviewed-by`) next to ticked G or H boxes, without the level line of its axis, isn't read: the boxes declare. Before the merge (`lint --declare-from`) it is an error of the description; in history it stays ignored.
- A message that declares one of generation and human review declares both, or it is an error ([5.4](#5-how-a-line-is-resolved)).

[How a line gets its levels](history.md#declaring-a-commit) summarises this grammar.

### 4.4 The review folder

1. The review folder is `reviews/`, or `[review] dir`. Its files need no declaration.
2. **Record files** are the `.toml` files directly in it that git doesn't ignore, holding an optional `version = 1` (the format of record files; a file without it is version 1, and `attest` writes it) and `[[attestations]]` tables with `path`, `blob` or `commit`, `AI-Review` (`A1`–`A3`), `AI-Reviewed-by` and `AI-Review-Findings`, and nothing else ([4.2.3](#42-signofftoml) applies to new keys). Files in its subfolders are never read. Each entry gives `commit` (a commit by its full hash, [4.2.7](#42-signofftoml), or `"self"`), or `path` and `blob` (`commit` may come with `path`); `commit = "self"` names the commit of the default branch's first-parent history that added the record file (for a pull request its merge or squash commit, before the merge the change under check; a file moved with the folder keeps its first commit), and goes without `blob`; `AI-Review` and `AI-Reviewed-by` are required, and so is `AI-Review-Findings` in a record file a change adds. A landed entry without findings counts with its level and leaves the findings of its lines as they were. Neither the folder nor a record file may be a symbolic link, nor may a folder above it be one: that is a configuration error (exit code `2`), since a change outside the folder could rewrite it. Record files are add-only and never rewritten, so their format and the grammar of [4.3](#43-commit-messages-and-pull-request-descriptions) stay readable beyond 1.x: a 2.0 that changes the format gives it a higher `version`, and still parses version 1 and resolves it as 1.x does.
3. **Which pull request adds which record.** A pull request that changes anything outside the review folder (a *change*) may add record files whose entries are all `commit = "self"`: the review of this very change, which its reviewer adds to its branch before the merge. A pull request that only adds files to the folder (a *review*) records reviews of what has landed: a `self` entry in it is an error, since its landing commit lands no line. An entry of any other kind in a change is an error too.
4. **Add-only.** The check before the merge fails a change that modifies, deletes or renames a file in it, except deleting a record file that covers no line or that can't be read (a rename of a record file that covers no line is a deletion and a new record), and a move of the folder with `[review] dir` (a protected setting), where each file keeps its name and content in the new folder and its place in the order.
5. **The only place for AI reviews.** An AI review, the one of a change before it lands as well as a later one, goes into a record file, never into `SIGNOFF.toml`, which declares no AI review at all ([4.2.6](#42-signofftoml)), nor into a commit message or description ([4.3](#43-commit-messages-and-pull-request-descriptions)). A record file holds no person's review.
6. The name `attest` gives a new record file, `reviews/<date>-<commit or file>.toml`, is not covered: name it with `--to` if you rely on it.
7. Record files count only with `[history]`. Without it, the folder's files need no declaration, and nothing else is checked of them.
8. **Repair.** In 1.x, a wrong landed AI review is cleared by starting fresh ([5.7](#5-how-a-line-is-resolved)), which resets every AI review up to a commit. A 1.x minor release may add a way to withdraw a single record entry: one a repository opts into, protected like `[history]`, that names the original entry by its file and position, keeps its bytes, and names the reason.

### 4.5 Static mode and history mode

A repository declares in one of two modes, which don't mix. A `[history]` table in `SIGNOFF.toml` selects history mode, unless it sets `enabled = false` (`enabled` is `true` by default); anything else is static mode. A repository without `SIGNOFF.toml` declares nothing: the check of a pull request checks only its description, against the built-in rules.

1. **Static mode.** Each file's levels are those of its annotation, all three of them (`annotate` and `init` write `AI-Review = "A0"` when no AI review is given). `[[commits]]` and `[[attestations]]` are a configuration error (exit code `2`), and `attest` and `correct` are refused (exit code `2`). There is no gate: `lint --declare-from` checks the description's built-in rules, that the change doesn't alter the protected keys, and, as plain `lint` does, that every file has a valid declaration. The results are self-declared, and say so: `--json` output has `"mode": "static"`, the text and Markdown reports and the HTML page carry a note, and badge labels end in ` (self-declared)`.
2. **History mode.** The lines are resolved as [section 5](#5-how-a-line-is-resolved) says, neither `SIGNOFF.toml` nor a message declares an AI review ([4.2.6](#42-signofftoml), [4.3](#43-commit-messages-and-pull-request-descriptions)), record files count ([4.4](#44-the-review-folder)), and the gate applies before the merge, to the change's AI review as its `self` records give it. `--json` output has `"mode": "history"`. A history mode that can't read history (no git work tree, or git isn't installed outside one) falls back to the annotations, as a warning says (which `lint --strict` fails on, as on every warning, [6.2](#62-exit-codes)), and its results are marked as static mode's; a shallow clone stops with exit code `2`.
3. **Switching.** Turning on `[history]` requires deleting the AI review keys of the annotations; turning it off requires deleting `[[commits]]` and `[[attestations]]`. Either is a configuration error until done, never a silent change of levels.

## 5. How a line is resolved

In history mode, the rules that turn history into the levels of a line are stable, and the [conformance corpus](#3-fixes-that-change-levels) pins examples of each. They are those of [How a line gets its levels](history.md), [Reviews](reviews.md), [Findings](levels.md#findings-f0-to-f3) and [Who writes what](signoff-toml.md#who-writes-what) as of 1.0.0, which are normative for this, in short:

1. **One owner.** The owner of a line is the commit that `git blame --first-parent` gives it on the default branch, with `-w` when `ignore-whitespace` is on and skipping the commits of the ignore-revs file (each by its full hash). The owner's message declares the line's generation and human review; a `[[commits]]` entry for the owner replaces the axes it gives. The owner's AI review is `A0` whenever its message or an entry declares it; the records raise it (5.3).
2. **Only the owner declares.** The commits inside a merge declare nothing; a `[[commits]]` entry for a commit that isn't on the default branch's first-parent history is an error of `lint`. A branch commit that says a higher `AI-Generation` than the pull request's description is an error of the pull request, before the merge. So merge and squash give the same levels.
3. **Reviews.** Each review level is the higher of the owner's and that of an attestation that covers the line. An attestation of a file's content covers the lines that content had, in that file as it is followed through renames (to an earlier name too, and not to another file that takes an old name); a copy of the content in another file isn't covered, and content restored byte for byte in that file is covered again, as long as the attestation is there (`gc` deletes one that covers no line). An attestation of a commit covers the lines that commit landed and still owns. On a tie, the names are the attestation's for the human review, and those of the review recorded last for the AI review. An invalid level is below every level.
4. **Nothing declared.** An owner that declares nothing leaves its lines to the file-level declaration (an annotation, whose AI review is `A0`), or fails `lint` under `undeclared = "error"` or after `require-trailers-since`. An owner that declares one of generation and human review but not the other is an error, unless an attestation gives the missing review.
5. **Findings.** Of the AI reviews of A1–A3 that gave findings and cover a line, the *anchor* is the one recorded last among those of the highest level. The line's findings level is the most severe of the anchor's findings and those of every such review recorded after it. So a later review replaces the anchor's findings only when it is at least as deep as the anchor, and any later review can raise them. Reviews are ordered only by when they were recorded (within one commit, a deterministic tie-breaker that says nothing about when the reviews were done: the records the commit adds by the path of their file, in byte order, each file's entries in their order): by the commit of the default branch that recorded them (a record file moved in one commit from the review folder of that time, as when the folder moves, keeps its place: each one of the same name and content its own); those of the change under check come last. A review covers only the lines its content had, so a review of older content recorded later counts after an earlier one, on the lines that content had. AI reviews are recorded only in record files of the review folder, a change's own review in its `self` records; `SIGNOFF.toml` sets no findings and can't change them, with two exceptions, both protected settings that a pull request can't change on its own: `[history] ai-reviews-since` resets every AI review up to one commit (5.7), and an annotation with `precedence = "override"` declares its files as a whole, without their reviews and findings. A line that a later commit changes is `F-` until a review covers it.
6. **Units.** A binary file (a NUL byte in the first 16,384 bytes of its content as git stores it), an empty file and a symlink are one unit, counted as one line, owned by the commit that last changed it, also when that commit is listed in the ignore-revs file (which only `git blame` of text lines reads). A text file's lines follow git's line diff also after a binary version of it: a line that was in the binary version keeps the levels of the commit that added it ([D6](#decisions)).
7. **Starting fresh.** With `[history] ai-reviews-since`, the record files that commit of the default branch (named by its full hash) or an earlier one added count for no line, `self` records included: those lines are `A0` without findings. Generation and human review don't change.
8. **Lines that haven't landed** are the diff against the newest commit of the default branch that `HEAD` contains, and fail nothing on their own.

**The order of resolution**, for one line, is this; the rules above and the pages they refer to say each step in full:

| Step | What | Result |
|---|---|---|
| 0 | Read `SIGNOFF.toml` and the record files | a record file that isn't valid ([4.4.2](#44-the-review-folder)) stops every command (exit code `2`), whatever it covers |
| 1 | An annotation with `precedence = "override"` matches the file | the annotation declares the line, with A0 and `F-`; the steps below don't apply |
| 2 | Find the owner (5.1, 5.2) | the commit `git blame --first-parent` gives the line, or none |
| 3 | Read the owner's message ([4.3](#43-commit-messages-and-pull-request-descriptions)) | its generation and human review, and their problems: conflicting levels of one key, an axis that key lines and ticked boxes give differently |
| 4 | Apply the owner's `[[commits]]` entries, the last entry that gives an axis winning | the axes they give replaced, with the problems of those axes (an axis that key lines and boxes give differently among them); an owner that the message or an entry declares has the AI review `A0` |
| 5 | An owner that declares nothing (5.4) | the file's annotation, or an error under `undeclared = "error"` or after `require-trailers-since` |
| 6 | Add the reviews that cover the line (5.3), without the record files `ai-reviews-since` resets (5.7) | each review level the highest; on a tie, the names of the last covering `[[attestations]]` entry of `SIGNOFF.toml` for the human review, of the review recorded last for the AI review |
| 7 | Work out the findings (5.5) | `F-`, or `F0`–`F3`: the anchor is the review recorded last among the deepest covering reviews that gave findings |
| 8 | Validate ([4.1](#41-levels-and-names)) | a missing axis (unless a review gives it), an invalid level or a missing name is an error of the line, and so are the problems of steps 3–4 that remain |

## 6. Commands

### 6.1 Commands and options

The commands `init`, `annotate`, `lint`, `report`, `diff`, `attest`, `correct`, `gc`, `badge`, `guide`, `pr-body` and `template`, the global options `--root` and `--version`, and every option of the [command reference](commands.md) of 1.0.0 are stable: their names, what they take, and what they do as the reference describes it. Options are given by their full names; an abbreviation (`--decl`) is a usage error, so that a new option never makes one ambiguous. New commands and options may be added. An option's default doesn't change in 1.x, except where the reference says it isn't covered (the name `attest` chooses for a new record file). How a command finds things on the host (the default branch from `origin` or the CI's event, the owner's template on GitHub) may adapt to changes of git and GitHub; `--landed`, `--base` and `default-branch` select explicitly. What `pr-body` prints depends on the repository's and its owner's templates on GitHub, so on the network and on `gh`; it is no result in the sense of [2](#2-what-a-result-depends-on).

### 6.2 Exit codes

| Code | Meaning | Who returns it |
|---|---|---|
| `0` | The command did what was asked. For `lint`: everything is declared and valid | every command |
| `1` | `lint` found a problem: a declaration missing or invalid, a record that points nowhere, a problem the check before the merge reports, no files found, or with `--strict` a warning | `lint` only |
| `2` | The command couldn't run: a usage error, an invalid or unreadable `SIGNOFF.toml` or record file, a setting that names something that doesn't exist (`default-branch`, `ignore-revs-file`, `require-trailers-since`, `ai-reviews-since`; `badge --commits` included), a shallow clone with `[history]` for a command that works out lines, a file that can't be read or written, a git that is missing, too old to read history or fails, or a `HEAD` that git can't read; with a message and no traceback | every command |
| `3` | An internal error: a bug in aisignoff, with the traceback and where to report it ([D3](#decisions)) | every command |
| `130` | Interrupted (Ctrl-C), as a shell reports it | every command |

`report`, `diff` and `badge` return `0` when they ran, whatever the declarations are. Where a failure shows: `report --json` in each file's and part's `errors` and in `problems` (what `lint` reports about the repository), and with `--declare-from` in `pull_request.errors`; `report --tree --json` in each node's `errors`, in `problems` and in `pull_request.errors`; `diff --json` in its totals (an invalid axis counts as undeclared) and in `problems`, which holds what is wrong with the repository and with the declaration given; `badge` counts a failing axis as undeclared or unknown and has no diagnostics. `lint` is the one command whose exit code says whether everything passes.

### 6.3 `--json` output, format 1

`report --json`, `report --tree --json` and `diff --json` write an object that contains `"format": 1` and `"aisignoff"` (the version that wrote it). Format 1 is the keys listed under [JSON output](report.md#json-output) in 1.0.0, with the meaning given there; a key the reference gives with a condition ("only with `[history]`", "with `--declare-from`", "only where a review gave one") is there only then, every other key always, and a value the reference allows to be `null` may be.

- New keys may appear in any 1.x release. A reader must ignore keys it doesn't know and should check `format`.
- Removing or renaming a key, or changing its meaning, type or scale, raises `format`, and happens only in 2.0.
- The text of `source`, of messages (`errors`, `problems`, `notes`, `note`), and of names that aisignoff writes itself (such as the A1 reviewer of a template without a model) is not covered, nor the order of an object's members.
- Counts are JSON numbers, which may have a fraction. Line numbers start at 1, and `runs` are ascending `[first, last]` pairs. `files` is sorted by path. A level that is missing is `null` in a file or part, and counted as `undeclared` in `counts` and `diff`'s totals; an invalid value is given as written.

### 6.4 Badges

`badge` writes `aisignoff-generation.json`, `aisignoff-human-review.json`, `aisignoff-ai-review.json` and `aisignoff-findings.json`, UTF-8, in the [shields.io endpoint](https://shields.io/badges/endpoint-badge) schema (`schemaVersion` 1, `label`, `message`, `color`). The file names and the schema are stable; the text of `label` and `message` and the colours are not, except the suffix ` (self-declared)` of static mode's labels ([4.5](#45-static-mode-and-history-mode)). `badge --commits` writes `ai-generation.json`, `ai-human-review.json` and `ai-review.json` in the same schema, under the same promise. Their labels carry no ` (self-declared)` suffix: they count the declarations of commits, which no static `SIGNOFF.toml` replaces.

### 6.5 `guide`

The roles `dev` and `review`, the markers `<!-- aisignoff:begin -->` and `<!-- aisignoff:end -->` that `init` and `guide --agents-md` write, and the skill folders `aisignoff-dev` and `aisignoff-review` are stable. The text of the guides is not: it follows the rules of the release.

### 6.6 pre-commit

The hook id `aisignoff-lint` in `.pre-commit-hooks.yaml` is stable.

## 7. The blame cache

The cache lives in `.git/aisignoff/`, the path a CI workflow restores and saves; that path is stable. Its files and their format are not: a release may stop using a cache an older one wrote, which costs one slower run. `AISIGNOFF_NO_CACHE=1` turns it off. A result never depends on the cache ([2.4](#2-what-a-result-depends-on)): a cache is used only by the aisignoff release, git version and blame options that wrote it, and a file that fails its check or doesn't hold what a cache holds is no cache. The cache is trusted like the repository's own `.git`: the example workflows let only the default branch's runs write it, so no pull request can.

## 8. Environment

| Variable | Effect | Stable |
|---|---|---|
| `GITHUB_REF` | a ref under `refs/heads/gh-readonly-queue/` makes `lint`, `report`, `diff` and `badge` read `HEAD` as landed, as `--landed` does | yes |
| `GITHUB_EVENT_PATH` | the event's default branch, when `origin` names none | yes |
| `AISIGNOFF_NO_CACHE` | any value other than empty, `0`, `false` and `no` (case and surrounding spaces ignored) turns the cache off | yes |
| `GITHUB_SHA`, `GITHUB_REPOSITORY`, `GITHUB_SERVER_URL` | links in the HTML report | no (the report isn't covered) |
| `GH_TOKEN`, `GITHUB_TOKEN` | `pr-body`, the check before the merge and `guide`, when they fetch the organisation's default (the template, the gate): the token for GitHub's API, read only when `gh` isn't on `PATH` or fails. `gh` on `PATH` is used first, with its own login | yes |
| `AISIGNOFF_EFFORT`, `CLAUDE_EFFORT` | `pr-body --model`: the effort to fill in, without `--effort` | yes |

**Platforms.** aisignoff 1.x supports Linux ([D4](#decisions)): its main use is in containers, such as GitHub Actions' runners. It supports the CPython versions that are not past their end of life when the release is made, from 3.11 on. A minor release may drop a Python version past its end of life. Git 2.34 is the lowest git of 1.0. A later minor release may raise it, after an earlier minor release has announced the new lowest version, once the Ubuntu LTS release that set the old one (22.04 for 2.34) has left Canonical's standard support. A patch release keeps the Python and git versions of its minor release. Other systems may work, but aren't tested, and that includes developers' macOS and Windows machines running the pre-commit hook. CI tests every supported Python version and the lowest supported git (a job in an Ubuntu 22.04 container).

## 9. What a repository must do

The promises above hold for a repository that meets the conditions below and those of other sections: [2.5](#2-what-a-result-depends-on) (pin git if the owner of a line next to an edit matters), [4.1](#41-levels-and-names) (who may change `SIGNOFF.toml`) and [7](#7-the-blame-cache) (only the default branch writes the cache). It:

- keeps the whole history of the default branch in CI (`fetch-depth: 0`);
- lands pull requests as a merge or squash commit, and lets that commit carry the pull request description, when it declares with descriptions;
- doesn't rewrite the history of the default branch, and moves it only by the hosting service landing a pull request (a merge or squash commit onto the branch's tip) or by a commit made on its tip directly (the protected settings). A merge pushed from a clone, whose first parent isn't the branch's previous tip, gives the lines of the pull requests it skips to itself; aisignoff doesn't detect it and doesn't support it;
- runs the same aisignoff version in its workflows and its pre-commit hook (exact pins are recommended, [1.5](#1-versions)).

## 10. Not covered

These may change in any release, with an entry under **Changed**:

- the wording and layout of human-readable output: `lint` messages, `report` text and Markdown tables, `diff` text;
- the HTML folder report, its look, its colours and its syntax highlighting;
- new warnings: `lint --strict` may become stricter in a minor release. Plain `lint` doesn't fail on a repository it accepted before, unless that repository relied on a bug that let an invalid declaration through; such a fix follows [section 3](#3-fixes-that-change-levels) and is listed under **Levels**;
- the Python modules of the package: importing aisignoff isn't supported;
- the example workflows and scripts in `examples/`, and the organisation's reusable workflows, which pin their own version;
- the layout of the TOML that commands write, and the names of record files that `attest` chooses;
- the guides' text and the model tiers;
- the gate's policy: the models of a ranking and their tiers, the recognition of model names and of self-checks (best effort), and how the organisation's default is fetched. The gate file's `version` says its format. Format 1 fixes, for the same rules files and the same resolved models, the syntax and evaluation of 1.0: the keys and their defaults, path globs matched as in `SIGNOFF.toml` (but each kind needs a rule whose path is exactly `**`, which is how the catch-all is found), which `[[model]]` entry counts between the two files (the repository's replaces the organisation's of the same name and version, if their vendors are equal or one gives none), the organisation's rules first and the repository's after them with the last matching rule counting, `inherit` and its values, and how `min-tier`, `tier-diff`, `min-human` and `min-ai` judge a declaration. New kinds of rules may be added, which a rules file opts into by using them; a rule a release doesn't know stops the check (exit code `2`). The rules are always those of the branch a pull request goes into, and a required default that can't be read stops the check (exit code `2`). A new gate format has a higher `version`, which an older release refuses with exit code `2` and says that the file needs a newer aisignoff; 1.x makes one only with an opt-in like [4.2.3](#42-signofftoml)'s or with 2.0. None of it applies to what has landed.

The [known limitations](limitations.md) say what the line model can't express, and where aisignoff is best effort.

## Decisions

Taken on 25 November 2026, except where a date says otherwise:

- **D1. When:** not yet. 1.0.0 waits; this page stays a draft until the maintainers set a date.
- **D2. Keys** (decided later that day): the keys stay as they are, and every key must be understood; an unknown key is an error everywhere. No prefix for optional keys: free-form notes go into TOML comments, reports and commit messages. `requires-aisignoff` says which release a repository needs.
- **D3. Exit codes:** a separate code `3` for internal errors, so that a bug in aisignoff can be told from a configuration error (`2`) and from a failed check (`1`).
- **D4. Platforms:** Linux only. The main use is in containers, such as GitHub Actions.
- **D5. git:** aisignoff keeps reading history through git, which is more robust and efficient than its own line diff would be. A change of git version is outside the promise of [3](#3-fixes-that-change-levels).
- **D6. A text file after a binary one** (25 November 2026, later in the day): follow git. `git blame` decides the owner of every line of a text file, and the check before the merge shows the same; being binary only makes a version one unit.
- **D7. Release candidates:** no release candidate of 1.0.0 will be published (the yanked `1.0.0rc1` to `1.0.0rc10` stay yanked); 1.0.0 follows the last 0.x release directly.
- **D8. Repairing a single review** (December 2026): reserved for an opt-in 1.x feature ([4.4.7](#44-the-review-folder)); in 1.0, `ai-reviews-since` is the repair.
- **D9. The preview and the record** (December 2026): the record is reproducible; the preview is what will land, with the exceptions of [2.6](#2-what-a-result-depends-on).
