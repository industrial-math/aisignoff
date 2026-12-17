# Development

```bash
git clone https://github.com/industrial-math/aisignoff
cd aisignoff
pip install -e . pytest
pytest
aisignoff lint      # the tool declares its own files, too (see SIGNOFF.toml)
```

With [uv](https://docs.astral.sh/uv/), `uv run pytest` installs the package and pytest (the `dev` dependency group) into `.venv` first.

aisignoff declares its own AI use with aisignoff: each pull request fills in the AI declaration of its template (`aisignoff pr-body`), and `aisignoff lint` checks the repository. Update `SIGNOFF.toml` in the same pull request when a change needs a correction or a person's review there.

## The conformance corpus

`tests/conformance/cases/` holds the worked examples of the 1.0 contract (section 3): each `.toml` file builds a small history step by step (the format is at the top of `tests/conformance/runner.py`) and says which levels and findings each line must get, and `lint`'s exit code. `tests/test_conformance.py` runs every case, landed as a merge and as a squash commit where the case says so, and once more from a warm blame cache. A case pins a result for all of 1.x: add one for every rule a change settles; change an expected result only for a fix under the contract's section 3, with the changelog's **Levels** entry. `tests/conformance/cases.sha256` lists the SHA-256 of every case file (without its `description` and `contract`, which are prose and a reference) and of `tests/conformance/runner.py`, and `tests/test_conformance.py` fails while a case or the runner and its line differ: after adding a case, or a change that section 3 allows, write it with `python scripts/corpus_manifest.py` (`--check` only compares). A new line is free; a changed line is a change of the baseline, which the pull request and the changelog name. The runner refuses a key it doesn't know, and runs aisignoff without the CI variables that change a result (`GITHUB_REF`, `GITHUB_EVENT_PATH`, the tokens).

A case can check the change as a pull request's CI run does: a `merge_preview` step merges the current branch into the default branch's tip and runs the check there with the target and topic supplied independently to `check-pr` (the runner's docstring says how).

A new case takes the next number. The number of a removed case is never given again, so the numbers have gaps (`RETIRED` in `tests/test_conformance.py` lists them). From 1.0.0 on, removing a case is a change of the baseline too.

Keep the corpus small and fast: a new case pins a rule that no case pins yet, with as few commits and previews as the rule needs. Almost all of its time is aisignoff's own work in the many commands it runs: after each commit, and four times at the end.

`tests/test_generated_histories.py` runs six histories for each of three fixed seeds. Set `AISIGNOFF_GENERATED` to the number of histories per seed to run a larger sample. A failure includes its seed and actions.

## Review evidence

A review keeps its scripts in an evidence folder next to its report (`reviews/<review>-evidence/`). They build throw-away repositories and run git in them, so they never run from inside this repository: copy the folder outside it first (to a scratch folder under `/tmp`), point its helper at that copy and at the aisignoff to test, and run the copies. A helper that falls back to the current folder when its scratch folder is missing would run git in the repository itself. A new evidence script starts by refusing to run when its scratch folder is missing:

```bash
scratch=/tmp/my-review                          # the copy's scratch folder
[ -d "$scratch" ] || { echo "no scratch folder $scratch: copy the evidence folder there first" >&2; exit 2; }
```

The committed evidence folders stay as the review left them.

CI runs the whole test suite on every supported CPython version, and once with the lowest supported git (2.34, in an Ubuntu 22.04 container). The other jobs use the git of GitHub's current Ubuntu runner image.

## Documentation

The documentation is built with [Zensical](https://zensical.org), from the Markdown files in `docs/`. The page order, theme and Markdown extensions are set in `zensical.toml`.

```bash
pip install -r docs/requirements.txt
zensical serve            # preview at http://localhost:8000, reloads on every change
zensical build --strict   # what CI runs: fails on broken links and anchors
```

`python scripts/check_docs.py` checks fenced command examples against argparse, and checks relative links, heading anchors and migration entries. Pytest runs the same check.

The *Docs* workflow builds the site on every pull request and publishes it to GitHub Pages on every push to `main`.

## Releasing

1. Set the version with `python scripts/set_version.py X.Y.Z`. It writes it into `pyproject.toml` (the source, which the package reads its version from), `uv.lock`, `CITATION.cff`, the pins of the example workflows and the pre-commit example, and the pages of the docs that show them to copy (`ci.md`, `cache.md`, and the line "aisignoff is at" of `compatibility.md`).
2. Write the changelog's entry: a section `## X.Y.Z` at the top of `docs/changelog.md`, with every entry marked by a bold lead-in that starts with **Breaking**, **Levels**, **Deprecated**, **Added**, **Fixed** or **Changed** (contract 1.4; `tests/test_review_038_changelog.py` checks it). `python scripts/set_version.py --check` says what is still missing; `tests/test_versions.py` runs the same check, so CI fails while a place disagrees with `pyproject.toml`.
3. Merge that to `main`.
4. Publish a GitHub release with the tag `vX.Y.Z`, e.g. `gh release create v0.4.3 --generate-notes`.

The *Publish to PyPI* workflow checks that the tag matches the version, runs the tests, builds the package and uploads it through PyPI's trusted publishing. No token is stored in the repository.
