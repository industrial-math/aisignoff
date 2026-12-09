# Evidence for the review of aisignoff 0.37.0 for 1.0 (`9a51113`)

The scripts of the three reviewers of [the report](../2026-12-09-v0.37.0-fable.md), one folder per scope.
Each builds its repositories from nothing and prints the output the report quotes.

| Folder | Scope |
|---|---|
| `T-20261209-11` | the contract as a document, and the upgrade path |
| `T-20261209-12` | the core logic against the contract |
| `T-20261209-13` | the interface, the gate, the environment and the conformance corpus |

## Running them

The scripts hold the path of the reviewers' scratch folder. Copy the folders there:

```bash
mkdir -p /tmp/v037-review
cp -r T-20261209-* /tmp/v037-review/
cd /tmp/v037-review/T-20261209-12 && python3 f1_stale_self.py
```

They call aisignoff as `/workspace/python/aisignoff/.venv/bin/aisignoff` (an editable install of the
reviewed commit): change that path in each folder's `lib.sh`, `lib.py` or `mk.py` to an aisignoff 0.37.0
of your own. They were run with git 2.47.3 and CPython 3.15.

- `T-20261209-11/build35.sh` and `upgrade.sh` need aisignoff 0.35.3 and 0.36.0 in virtual environments
  `old35/` and `old36/` of that folder (`uv venv old35 && uv pip install --python old35/bin/python aisignoff==0.35.3`,
  and the same for 0.36.0).
- `T-20261209-13/corpus_env.py` imports the conformance runner: run it with the Python that has aisignoff
  installed, and with the repository's path as the script names it.
