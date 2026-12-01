# Evidence for the aisignoff 0.26.0 review

The [review report](../2026-12-01-v0.26.0-sol.md) refers to cases R1–R16 in [the release output](probe-0.26.0.txt) and [the parent output](probe-0.25.2.txt). The probe prints observations alongside expectations and exits 0 when it completes. Compare the output, including statuses and levels, to evaluate each case. It requires Linux, Git and Python 3.11 or later. Each run creates and removes its own temporary repositories under `/tmp`.

From the release checkout, run the new probe with the locked CLI executable.

```sh
uv sync --locked --group dev
evidence=reviews/2026-12-01-v0.26.0-sol-evidence
python3 -I "$evidence/probe_release.py" "$PWD/.venv/bin/aisignoff"
```

Build the parent in a temporary archive and pass its CLI executable to the same probe.

```sh
parent=$(mktemp -d /tmp/aisignoff-v0252.XXXXXX)
git archive 73dfd4d | tar -xf - -C "$parent"
(cd "$parent" && uv sync --locked --group dev)
python3 -I "$evidence/probe_release.py" "$parent/.venv/bin/aisignoff"
```

[pytest.txt](pytest.txt) comes from `uv run --locked pytest -q` in the release checkout. To reproduce [the added-test run on the parent](added-tests-on-parent.txt), copy only the new test file into that temporary archive and run it there.

```sh
cp tests/test_review_0252.py "$parent/tests/"
(cd "$parent" && uv run --locked pytest -q tests/test_review_0252.py)
```

[prior-probes/](prior-probes/) contains the 0.25.2 review's probe outputs when using the 0.26.0 CLI. Some scripts resolve scratch paths next to `__file__`; use a temporary copy. Its `exit-status.txt` lists script completion, while the individual logs carry the case results. The older probes' expectations predate the release's documented behavior changes.

```sh
prior=$(mktemp -d /tmp/aisignoff-prior-probes.XXXXXX)
cp -R reviews/2026-11-30-v0.25.2-1.0-opus-evidence/. "$prior"
for group in config grammar resolve git-exit reviewer; do
  for script in "$prior/$group/"*probe*.py; do
    python3 -I "$script" "$PWD/.venv/bin/aisignoff"
  done
done
```

[checkout-lint.txt](checkout-lint.txt) records `uv run --locked aisignoff lint --strict` in the release checkout. [review-lint.txt](review-lint.txt) records the check after the records were created. It used an empty file for `--declare-from` and the release ref `origin/main` for `--base`. The probe output can vary in commit abbreviations and temporary directory names.
