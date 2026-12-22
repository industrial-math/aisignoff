# Development

This page is for anyone who changes AIsignoff itself: its code, its tests or these pages. It says how to run the tests, how the conformance corpus and the documentation are checked, and how a release is made.

```bash
git clone https://github.com/industrial-math/aisignoff
cd aisignoff
pip install -e . pytest
pytest
aisignoff lint      # the tool declares its own files, too (see SIGNOFF.toml)
```

With [uv](https://docs.astral.sh/uv/), `uv run pytest` installs the package and pytest (the `dev` dependency group) into `.venv` first. `python scripts/run_tests.py` runs the suite in several pytest processes at once (`--jobs N`, at most 4 by default), which takes a fraction of the time.

AIsignoff declares its own AI use with AIsignoff: each pull request fills in the AI declaration of its template (`aisignoff pr-body`), and `aisignoff lint` checks the repository. Update `SIGNOFF.toml` in the same pull request when a change needs a correction or a person's review there.

## Tests

CI runs the whole suite on every supported CPython version, and once with the lowest supported git (2.34, in an Ubuntu 22.04 container). The other jobs use the git of GitHub's current Ubuntu runner image.

`tests/test_generated_histories.py` runs six histories for each of three fixed seeds. Set `AISIGNOFF_GENERATED` to the number of histories per seed to run a larger sample. A failure prints its seed and actions.

## The conformance corpus

`tests/conformance/cases/` holds the worked examples of the [1.0 contract](contract.md#3-fixes-that-change-levels). Each `.toml` file builds a small history step by step and says which levels and findings each line must get, and `lint`'s exit code. The format is at the top of `tests/conformance/runner.py`. A `merge_preview` step merges the current branch into the default branch's tip and runs `check-pr` there, as a pull request's CI run does. `tests/test_conformance.py` runs every case, landed as a merge and as a squash commit where the case says so, and once more from a warm blame cache.

- **A case pins a result for all of 1.x.** Add one for every rule a change settles. Change an expected result only for a fix under section 3 of the contract, with an entry under **Levels** in the changelog.
- **The manifest.** `tests/conformance/cases.sha256` lists the SHA-256 of what each case asserts and builds, and of the runner. The test fails while a case or the runner and its line differ. After adding a case, or a change that section 3 allows, write it with `python scripts/corpus_manifest.py` (`--check` only compares). A new line is free; a changed line is a change of the baseline, which the pull request and the changelog name.
- **Numbers.** A new case takes the next number. The number of a removed case is never given again (`RETIRED` in `tests/test_conformance.py` lists them).
- **Keep it small.** A new case pins a rule that no case pins yet, with as few commits and previews as the rule needs.

The runner refuses a key it doesn't know, and runs AIsignoff without the variables of [contract 8](contract.md#8-environment).

## Review evidence

A review keeps its scripts in an evidence folder next to its report (`reviews/<review>-evidence/`). They build throw-away repositories and run git in them, so they never run from inside this repository: copy the folder outside it first (to a scratch folder under `/tmp`), point its helper at that copy and at the AIsignoff to test, and run the copies. A helper that falls back to the current folder when its scratch folder is missing would run git in the repository itself. A new evidence script starts by refusing to run when its scratch folder is missing:

```bash
scratch=/tmp/my-review                          # the copy's scratch folder
[ -d "$scratch" ] || { echo "no scratch folder $scratch: copy the evidence folder there first" >&2; exit 2; }
```

The committed evidence folders stay as the review left them.

## Documentation

The documentation is built with [Zensical](https://zensical.org) from the Markdown files in `docs/`. `zensical.toml` sets the order of the pages, the theme and the Markdown extensions.

```bash
pip install -r docs/requirements.txt
zensical serve            # preview at http://localhost:8000, reloads on every change
zensical build --strict   # what CI runs: fails on broken links and anchors
```

The pages come in four kinds: concepts explain, guides give steps, reference pages list exact syntax, and the project pages hold the contract, compatibility, the upgrade notes and the changelog. A fact lives in one place, and other pages link to it. A rule that 1.x keeps is stated in `contract.md`; the other pages link to its section.

`python scripts/check_docs.py` checks the fenced command examples of `docs/` and of the guides against AIsignoff's argument parser, the relative links and heading anchors, and that every **Breaking** release of the changelog has its "To" section in the upgrade notes (also in the archive pages of 0.x). `tests/test_docs.py` runs it, and also checks that every link into the site from the package, its metadata and the examples names a page and heading that exist: the code prints some of them, such as the page of the levels.

The *Docs* workflow builds the site on every pull request and publishes it to GitHub Pages on every push to `main`.

## Releasing

1. Write the changelog's entry while the release is prepared: a section `## X.Y.Z (unreleased)` at the top of `docs/changelog.md`. Every entry starts with a bold word: **Breaking**, **Levels**, **Deprecated**, **Added**, **Fixed** or **Changed** ([contract 1.4](contract.md#s1-4)). `tests/test_review_038_changelog.py` checks it. A **Deprecated** entry names the replacement, or says there is none, and the deprecated use shows a note where AIsignoff can see it; 2.0.0 may remove it three months after the release at the earliest ([contract 1.3](contract.md#s1-3)). A **Breaking** release (2.0) also gets its section `## To X.Y` in `docs/migrating.md`.
2. Set the version with `python scripts/set_version.py X.Y.Z`. It writes it into `pyproject.toml` (the source, from which the package reads its version), `uv.lock`, `CITATION.cff`, the pins of the example workflows and of the pre-commit example, and the pages that show them to copy (`ci.md`, `cache.md`, and the line "AIsignoff is at" of `compatibility.md`). Remove "(unreleased)" from the changelog's heading. `python scripts/set_version.py --check` says what is still missing; `tests/test_versions.py` runs the same check, so CI fails while a place disagrees with `pyproject.toml`.
3. Renew the picture of the folder report on [Reports](report.md#the-interactive-report), which shows the version and the date: `.venv/bin/python scripts/make_report_screenshot.py` builds a synthetic repository in a temporary folder, writes its report and replaces `docs/assets/folder-report.png` with a screenshot by headless Chromium (`/usr/bin/chromium`, or `--chromium PATH`). CI doesn't run it. Look at the picture before you commit it.
4. Merge that to `main`.
5. Publish a GitHub release with the tag `vX.Y.Z`, for example `gh release create v1.0.1 --generate-notes`.

The *Publish to PyPI* workflow checks that the tag matches the version, runs the tests, builds the package and uploads it through PyPI's trusted publishing. No token is stored in the repository.
