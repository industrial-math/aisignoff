# Reproducing the 0.28.7 contract findings

From the checkout, with Linux, Git, Python 3 and uv available:

```sh
uv sync --locked --group dev
python3 reviews/2026-12-03-v0.28.7-contract-sol-evidence/check.py
```

Pass one or more case names to run only those cases. The script runs the checkout's
`uv run --locked aisignoff` inside a separate temporary Git repository under `/tmp`
for each case, including files, commits, merge parents and working-tree changes.
The repositories are removed on exit. The script prints the exact command, standard
input when supplied, the exit status and the output. For long JSON objects it prints
the fields relevant to the finding. [Captured 0.28.7 output](results.txt)

| Case | What it exercises |
|---|---|
| `record_move` | Two byte-identical old reviews, then a critical review, then an exact move of the folder |
| `side_blob` | A reviewed side-branch snapshot that omitted a line retained by the merge |
| `topic_merge` | A real topic-branch merge whose first parent is the default branch, with an empty follow-up commit as a control |
| `reviewer_word` | The reviewer parser on an A2 box containing `Models supported:` |
| `cache_locale` | The same UTF-8 repository path and C locale with the blame cache enabled and disabled |
| `report_errors` | The same missing record target in lint, flat and tree JSON reports, and diff JSON |
| `badge_boundary` | A `require-trailers-since` cutoff that exists only on a topic branch |
| `bot_author` | A landed template with a bot author and no responsible person line |
