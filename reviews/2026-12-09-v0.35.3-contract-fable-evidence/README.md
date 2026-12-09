# Evidence for the review of the 1.0 contract (aisignoff 0.35.3, `f4e7d4e`)

The scripts behind the findings of [the report](../2026-12-09-v0.35.3-contract-fable.md). Each builds its
repositories from nothing and prints the command output the report quotes.

## Running them

The scripts were written for a scratch folder and hold its path. Copy the folders there:

```bash
mkdir -p /tmp/contract-review
cp -r T-20261209-* orch /tmp/contract-review/
cd /tmp/contract-review/T-20261209-4 && python3 t8_foxtrot.py
```

They call aisignoff as `/workspace/python/aisignoff/.venv/bin/aisignoff` (an editable install of the
reviewed commit): change that path in the `lib.sh` or `lib.py` of each folder, and at the top of the
scripts in `orch/`, to an aisignoff 0.35.3 of your own. They were run with git 2.47.3 and CPython 3.15.

| Folder | Scope | Report findings |
|---|---|---|
| `T-20261209-1` | inputs, isolation, cache, environment (contract 2, 7, 8) | 6, 7, 16 |
| `T-20261209-2` | the grammar of messages (4.3) | 2, 13, 20 |
| `T-20261209-3` | `SIGNOFF.toml`, record files, modes, exit codes (4.2, 4.4, 4.5, 6.2) | 18, 19, 21 |
| `T-20261209-4` | how a line is resolved (5) | 1, 3, 11, 12 |
| `T-20261209-5` | commands, JSON, badges, the gate (6, 10) | 8, 14, 17, 21 |
| `orch` | the fallback outside a work tree, abbreviated hashes | 4, 5 |

Notes:

- `T-20261209-2/render.mjs` renders a message as CommonMark with micromark 4, read from a
  `node_modules` folder of another project on the reviewer's machine; without it, the scripts still show
  what aisignoff reads.
- `T-20261209-1/gate_env.sh` makes requests to `api.github.com` (for an organisation that doesn't
  exist, once with the dummy token `x`).
- `orch/abbrev.sh` searches a second commit object with the same seven digits (`collide.py`, about half
  a minute on four cores).
- `T-20261209-5/fakebin/gh` stands in for `gh` and serves the organisation's default gate from a file.
