# Evidence for the review of aisignoff 0.42.0 (`c4c9741`)

The scripts of the two reviewers of [the report](../2026-12-10-v0.42.0-sol-opus.md). Each builds its
repositories from nothing and prints the output the report describes.

| Folder | Reviewer |
|---|---|
| `T-20261210-10` | Claude Opus 5.5 |
| `T-20261210-11` | GPT Sol 6.2 |

The scripts hold the path of the reviewers' scratch folder and call aisignoff as
`/workspace/python/aisignoff/.venv/bin/aisignoff` (an editable install of the reviewed commit). To run them,
copy the folders to `/tmp/v042-review/` and change that path in `lib.sh` (Opus) and `repro-lib.sh` (Sol) to
an aisignoff 0.42.0 of your own:

```bash
mkdir -p /tmp/v042-review && cp -r T-20261210-* /tmp/v042-review/
cd /tmp/v042-review/T-20261210-10 && bash s1_required_default_bypass.sh
```

`T-20261210-11/manifest-metadata.py` imports from the repository: run it with the Python that has aisignoff
installed. They were run with git 2.47.3 and CPython 3.15.
