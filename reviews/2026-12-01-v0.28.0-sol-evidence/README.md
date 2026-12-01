# Evidence for the aisignoff 0.28.0 review

`check.py` runs the CLI against disposable Git repositories created under `/tmp`. The inputs include ranked example models, local branches, synthetic review records, and local stubs for `gh` and urllib that return a gate file or a simulated HTTP error. The network test uses no GitHub account or real credentials.

Run from the root of the 0.28.0 checkout:

```sh
uv sync --locked --group dev
python3 reviews/2026-12-01-v0.28.0-sol-evidence/check.py .venv/bin/aisignoff
```

To include the comparison for finding 9, extract the 0.27.0 source and give the script its `src` path. Only that comparison sets `PYTHONPATH` to the extracted source.

```sh
baseline=$(mktemp -d /tmp/aisignoff-v027-review.XXXXXX)
git archive v0.27.0 src | tar -x -C "$baseline"
python3 reviews/2026-12-01-v0.28.0-sol-evidence/check.py .venv/bin/aisignoff "$baseline/src"
```

[The captured output](results.txt) identifies each finding by its number in the report. An exit of 0 from the script means the fixtures reproduced the observed 0.28.0 behavior and the controls matched. Each CLI call prints the exit expected from the documented behavior and the actual exit.
