# Evidence for the review of aisignoff 0.40.0 (`d0a4b17`)

The scripts of the two reviewers of [the report](../2026-12-10-v0.40.0-sol-opus.md). Each builds its
repositories from nothing and prints the output the report describes.

| Folder | Reviewer |
|---|---|
| `T-20261210-3` | Claude Opus 5.5 |
| `T-20261210-4` | GPT Sol 6.2 |

The scripts hold the path of the reviewers' scratch folder and call aisignoff as
`/workspace/python/aisignoff/.venv/bin/aisignoff` (an editable install of the reviewed commit). To run them,
copy the folders to `/tmp/v040-review/` and change that path in `lib.sh` (Opus) and `repo-lib.sh` (Sol) to
an aisignoff 0.40.0 of your own:

```bash
mkdir -p /tmp/v040-review && cp -r T-20261210-* /tmp/v040-review/
cd /tmp/v040-review/T-20261210-3 && bash a_rewrite_under_record.sh
```

They were run with git 2.47.3 and CPython 3.15.
