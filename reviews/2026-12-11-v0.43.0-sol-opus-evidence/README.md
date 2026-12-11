# Evidence for the review of aisignoff 0.43.0 (`d292d2b`)

**Run these scripts only from a copy outside any repository you care about.** They build throw-away
repositories under the folder their helper names; when that folder doesn't exist, their git commands run
where you are.

The scripts of the two reviewers of [the report](../2026-12-11-v0.43.0-sol-opus.md). Each builds its
repositories from nothing and prints the output the report describes.

| Folder | Reviewer |
|---|---|
| `T-20261211-1` | Claude Opus 5.5 |
| `T-20261211-2` | GPT Sol 6.2 |

They hold the path of the reviewers' scratch folder and call aisignoff as
`/workspace/python/aisignoff/.venv/bin/aisignoff` (an editable install of the reviewed commit). To run them,
copy the folders to `/tmp/v043-review/` and change that path in `lib.sh` (Opus) and `repro-lib.sh` (Sol) to
an aisignoff 0.43.0 of your own:

```bash
mkdir -p /tmp/v043-review && cp -r T-20261211-* /tmp/v043-review/
cd /tmp/v043-review/T-20261211-2 && bash base-rename.sh
```

`T-20261211-1/fakebin/gh` stands in for `gh` and serves the organisation's default gate from a file. They
were run with git 2.47.3 and CPython 3.15.
