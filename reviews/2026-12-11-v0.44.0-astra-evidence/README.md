# Evidence for the review of aisignoff 0.44.0 (`36292b1`)

**Run these scripts only from a copy outside the repository.** `common.sh` refuses to run unless it is in
the folder its guard names: copy the folder, and set that path (the line with `S guard`) and the path of
aisignoff (`A=`) to your own.

```bash
mkdir -p /tmp/v044-review && cp -r . /tmp/v044-review/T-20261211-4
cd /tmp/v044-review/T-20261211-4 && bash gate_reviews.sh
```

The scripts of [the report](../2026-12-11-v0.44.0-astra.md), by GPT Astra 6.3. Each builds its repositories
from nothing and prints the output the report quotes. They were run with git 2.47.3 and CPython 3.15
(`runtimes.sh` also with 3.13).
