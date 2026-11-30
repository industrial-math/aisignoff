# Evidence of the 1.0 readiness review of aisignoff 0.25.2

Probe scripts written for [the report](../2026-11-30-v0.25.2-1.0-opus.md), each with its recorded output next to it
(`*-results.txt`, from aisignoff 0.25.2 at `ee009f2`, git 2.47.3, Python 3.11.18, Linux). Every script builds scratch
repositories and takes the aisignoff executable as its only argument:

```sh
uv sync --locked --group dev
python3 -I reviews/2026-11-30-v0.25.2-1.0-opus-evidence/resolve/probe_order.py "$PWD/.venv/bin/aisignoff"
```

| Folder | Contract | What it checks |
|---|---|---|
| `git-exit/` | §2, §6.2 | the machine's git configuration and environment, locale, cache equivalence, exit codes (135 cases). These scripts build their repositories under `/tmp/aisignoff-review/git-exit/` |
| `grammar/` | §4.1, §4.3 | key lines, template boxes, the findings line, model names and self-checks, in descriptions (179 cases) and landed commits; the `pr-body` round trip |
| `config/` | §4.2, §4.4 | unknown keys and `requires-aisignoff`, globs, `init`/`annotate`/`attest`/`correct`/`gc`, the add-only review folder, policy minimums |
| `resolve/` | §5, §6.3, §6.4, §7 | line resolution, the view before the merge against the view after it, the order of reviews, cache equivalence, JSON keys, `badge --commits` |
| `resolve/earlier/` | | the outputs of the earlier reviews' scripts (`2026-11-25-v0.23.0-codex-evidence/unit_boundaries.py`, `2026-11-27-v0.24.0-codex-evidence/badge_cases.py`) rerun against 0.25.2 |
| `reviewer/` | §6.2, §6.4 | `pr-body` with a template that isn't UTF-8; `badge --commits` with an A2 that names no reviewer |

Lines marked `DIFF`, `BAD` or `FAIL` are the cases the report discusses; a few are expectations the report sets
aside (`grammar/probe_description-results.txt` K20 and F03, and the lines that the legend of
`git-exit/probe_machine_config-results.txt` marks as not a finding).
