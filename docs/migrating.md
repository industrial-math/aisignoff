# Upgrading

Check the [changelog](changelog.md) for **Breaking** changes before raising the version your workflows pin. Every line is worked out from the whole history on each run, so a release that changes how a line is read can change the levels of existing lines; the changelog says when.

## To 0.30

0.30 removes what earlier releases still read for old repositories. What it refuses is a configuration error (exit code `2`), so settle it with 0.29 first. Commit steps 1 to 3 to the default branch directly, before or with raising the pin: while the default branch's `SIGNOFF.toml` has something 0.30 refuses, the check of a pull request with 0.30 stops with exit code `2`. Run `aisignoff report` before and after.

1. **Move the AI reviews out of `SIGNOFF.toml`.** An `[[attestations]]` entry there records a person's review only: one that gives `AI-Review`, `AI-Reviewed-by` or `AI-Review-Findings` is a configuration error. Move each such entry unchanged into a new `.toml` file of the [review folder](history.md#the-review-folder), committed to the default branch directly, or delete it. An entry that also gives `Human-Review` and `Reviewed-by` keeps those in `SIGNOFF.toml`, and only its AI review moves. A moved review keeps its levels, except where a review of the same lines was recorded after it: the moved one is now the later review there.
2. **Take A1–A3 out of `[[commits]]`.** A `[[commits]]` entry may set `AI-Review` only to A0: A1–A3, or `AI-Review-Findings`, are a configuration error. Set `AI-Review = "A0"` there and delete its `AI-Reviewed-by` and `AI-Review-Findings` (or delete the whole entry if it sets nothing else), and record the review with `aisignoff attest --commit REV -a A2 --findings … --ai-reviewed-by …`.
3. **Delete the removed keys:** `[policy]` and `[history] merge-method` (removed in 0.29), and `[review] recheck`. Also delete `AI-Generation` and `Assisted-by` from `[[attestations]]` entries: they were ignored with a warning, and are now a configuration error. Correct the generation of a commit with a `[[commits]]` entry instead.
4. **Delete the corrections of commits inside a pull request.** A `[[commits]]` entry for a commit that isn't on the default branch's first-parent history fails `lint` (it was a warning), and `aisignoff correct` refuses such a commit: correct the merge or squash commit that landed it. Such an entry covers no line, so a pull request may delete it; `aisignoff gc` of 0.29 deletes them all (0.30's `gc` stops while `lint` reports them).
5. **Rename `--allow-policy-change` to `--allow-protected-change`** in your workflows; the old name is gone. Drop `--signoff` from `aisignoff attest` calls: a person's review goes into `SIGNOFF.toml` anyway, an AI review never.
6. **Delete a leftover `SIGNOFF.snapshot.json`** (written by `aisignoff freeze` up to 0.16): it is now an ordinary file, which needs a declaration. An `AIDECL.toml` is not read at all.
7. **Raise the pin** to 0.30.

## To 0.29

0.29 removes features that few repositories used. Run `aisignoff report` before and after raising the pin.

1. **Move a `[policy]` to the gate,** and delete the table. Its minimums go into the gate's `[[review]]` rules, `min-human` and `min-ai` ([Minimum levels](levels.md#minimum-levels)): `[policy] "*" = { human = "H1" }` becomes `[[review]] path = "**"` with `min-human = "H1"`. Commit the change to the default branch directly, before or with raising the pin.
2. **Remove `merge-method`** from `[history]`, and land pull requests as a merge or squash commit, which declares their lines with the description ([Merge or squash](history.md#merge-or-squash)). Rebase is no longer supported.
3. **Release branches are gone.** `--landed` always takes `HEAD`'s first-parent history as the default branch's. On a release branch of its own, a merge that syncs from the default branch owns the lines it brings in and needs declaring like any commit; a release built from the default branch is checked as before.
4. **Reviews count in the order they were recorded,** whatever content they saw: a review of older content recorded later (`attest --at`) now counts after an earlier one, on the lines its content had ([The later review counts](history.md#the-review-folder)).
5. **Fewer notes.** No note for `git pull` merges with declared commits inside, nor for a pull request merged into another that declared a higher generation; a revert is noted only by its own message. Lines are owned as before.
6. **`gc` counts owners only.** A `[[commits]]` entry for a commit inside a merged pull request covers no line, so `gc` deletes it.
7. **`badge --commits`** no longer maps `AI-Verification: V0`–`V3` and `AI-Review: A-`: those axes count as `unknown`, as `lint` reads them.

Older releases: see the [documentation of v0.29.2](https://github.com/industrial-math/aisignoff/blob/v0.29.2/docs/migrating.md).
