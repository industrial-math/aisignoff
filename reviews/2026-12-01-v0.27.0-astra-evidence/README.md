# Reproducing the 0.27.0 review

Run from the root of the checkout at `d632ee5d9d13d4cdb365f193a844d1fa1ed8c095` on Linux. The probe takes the aisignoff executable as its first argument. Use the Python interpreter in the same locked environment, since the migration script and two suite fixtures import this checkout. Git and a headless `chromium` executable on PATH are needed for the full run.

```sh
uv sync --locked --group dev
.venv/bin/python reviews/2026-12-01-v0.27.0-astra-evidence/probe.py .venv/bin/aisignoff
PYTEST_ADDOPTS=-rs uv run --locked pytest -q
```

Append any case names to run just those scenarios. For example, this compares the review-only gate with a PR declaration and checks the effect of collecting a dead record before a revert.

```sh
.venv/bin/python reviews/2026-12-01-v0.27.0-astra-evidence/probe.py .venv/bin/aisignoff record_gate gc_revert
```

Each case gets its own temporary directory under `/tmp`. The script makes disposable local commits, runs the installed CLI, and prints observations. A displayed nonzero exit is the exit of the command under observation. A zero exit from the probe means it collected the observations successfully. Compare them with the expected behavior in the numbered report. Temporary paths, helper-generated hashes, and elapsed times may differ on a rerun.

| Report items | Cases | What is compared |
|---|---|---|
| 1–3 | `markers`, `record_gate`, `ancestor_check` | Repeated guide refresh, new declarations through two entry points, and the HTML reader's path checks |
| 4–8 | `resurrect`, `gc_revert`, `branch`, `ignored`, `paths`, `pending` | Cached and uncached review coverage, dead-record collection, branch identity, personal Git excludes, exact annotation paths, and an unsigned feature |
| 9–12 | `mixed`, `migrate`, `modern_boxes`, `conflicting_axis` | Part versus file findings, migration versus the PR gate, preview versus landed findings, and correction of one axis |
| 13–17 | `form_review`, `delete_generation`, `permissions_only`, `named_record`, `deletion_panel` | A dispatched job versus its PR body, a deletion-only commit, two identical blobs with different modes, record arrival order, and rendered browser text |
| 18–22 | `badge`, `merge_example`, `quickstart`, `guard`, `bot_history` | Documented badge and merge outcomes, the literal quick-start snippet, the suite's own text guard, and the contract's bot rule |
| 23–26 | `form_review`, `restate`, `signoff_help` | Both issue-form operations, the assistant test's expected downstream behavior, a proposed correction, and the advertised writer option |

The workflow dry run uses the repository's existing local fixture and captures the generated body. The guard check reuses the actual text fixture and description from the test. The security case traces an in-memory path double against the installed package. The HTML case generates a report and reads its rendered file panel. No API credentials are required.

[CLI and browser observations](output.txt) · [Test suite and skip reason](pytest.txt) · [Review report](../2026-12-01-v0.27.0-astra.md)
