# Reproduce the 0.28.6 review findings

Run these commands from the repository root with Git, uv and Python 3 available.

```bash
python3 reviews/2026-12-03-v0.28.6-sol-evidence/check.py
python3 reviews/2026-12-03-v0.28.6-sol-evidence/check_workflow.py
```

Pass a case name to `check.py` to run a single reproduction. The report names each case. Both scripts create their repositories under `/tmp` and clean them up. They use `UV_PROJECT` to run the checkout's `uv run --locked aisignoff` inside each scratch repository. The Python scripts set up the exact Git history and declaration text. The transcripts show command exit codes and selected fields from the actual JSON output.

The workflow reproduction executes the example's embedded Python and the example badge workflow's lint command. It uses a local bare Git remote and a stub GitHub API that returns HTTP 422 when the request includes an input the dispatched workflow does not declare. No GitHub Actions job is required.

[CLI transcript](results.txt) · [Workflow transcript](workflow-results.txt)
