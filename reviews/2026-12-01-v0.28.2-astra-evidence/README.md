# Reproduce the v0.28.2 review

From the checkout at tag v0.28.2, with git, Python and headless Chromium on PATH, run the following commands. The probe resolves its executable argument before changing directories, creates fresh git repositories under /tmp, and deletes them on exit. Its assertions pin the **observed** release behaviour. A fix can therefore cause a probe assertion to fail. The report gives the intended result separately.

```sh
uv sync --locked --group dev
python3 reviews/2026-12-01-v0.28.2-astra-evidence/probe.py .venv/bin/aisignoff
uv run --locked pytest -q
uv run --locked pytest -q tests/test_signoff_request.py::test_an_ai_review_isnt_recorded_with_the_form
uv run --locked pytest -q -rs tests/test_signoff_assistant.py
empty=$(mktemp)
uv run --locked aisignoff lint --base origin/main --declare-from "$empty"
rm "$empty"
```

[probes.txt](probes.txt) records the return codes and distinguishing outputs. P13 uses a local stub for gh and reserved .invalid hostnames. P14 opens the generated report as a local file in Chromium. P15 uses a harmless username in a URL that cannot name an owner. Temporary paths and git commit IDs vary between runs. The full pytest result, issue-form regression, assistant module skip and final review gate are captured in [pytest.txt](pytest.txt), [form.txt](form.txt), [assistant-skip.txt](assistant-skip.txt) and [lint.txt](lint.txt).
