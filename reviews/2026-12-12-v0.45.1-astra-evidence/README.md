# Evidence for the review of aisignoff 0.45.1 (`7551353`)

**Run these scripts only from a copy outside the repository.** `common.py` refuses to run unless it is in
the folder it names (`ROOT`): copy the folder, and set `ROOT` and the path of aisignoff (`A`) to your own.

```bash
mkdir -p /tmp/v0451-review && cp -r . /tmp/v0451-review/T-20261212-1
cd /tmp/v0451-review/T-20261212-1 && python3 alias.py
```

The scripts of [the report](../2026-12-12-v0.45.1-astra.md), by GPT Astra 6.3. Each builds its repositories
from nothing and prints the output the report quotes. They were run with git 2.47.3 and CPython 3.15
(`toml.py` also with 3.13).
