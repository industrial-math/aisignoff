# Decisions

Append-only. Newest last.

## D1 · 2026-12-14 · Review rules of aisignoff stay restrictive: where main and a change touch the same thing, the change takes main in first

_by claude-code_

User decisions 2026-12-09..13 (aisignoff 0.36-0.46). Do not undo without asking:
- A dev review is a `self` record entry with path + blob per file; the check before the merge compares the blob with the branch tip. A clean merge at landing is git's and not compared (D13). Not a security mechanism; a spot check against honest mistakes.
- Commit + file is the finest unit of a review; findings per file (attest --finding). No line ranges.
- AI reviews only in record files, never in messages; messages declare G and H.
- The gate file is a protected setting (fixed path, only edited); the gate judges what the change itself declares. An org default this release can't read stops every check (exit 2).
- A change that edits a file main renamed/deleted, or a protected file main also changed, fails: take main in first (0.46).
- A file of a commit is named as the commit had it; no name-now fallback.
- Whole-change AI level = lowest over the files that land lines.
- TOML version follows the Python (1.0 recommended, 1.1 on CPython >= 3.15). Copy-under-old-name case stays a documented limitation. Restrict rather than add mechanisms; avoid rewriting code that introduces new edge cases.
- User waits with 1.0; says "for 1.0" to reviewers so they focus on logic.

## D2 · 2026-12-14 · How aisignoff work is run: neutral independent reviews, workers per round, verification by the orchestrator

_by claude-code_

Process that worked (2026-12-09..13): per round one worker in a worktree /tmp/wt/aisignoff-<n> on branch claude/<n>-<topic> from origin/main, brief = decisions only; orchestrator merges into claude/v<version>-<topic>, writes changelog (bold lead-in: Breaking/Levels/Added/Fixed/Changed), sets version (scripts/set_version.py), regenerates scripts/corpus_manifest.py, runs the suite normally AND in a CI-like env (GITHUB_ACTIONS, GITHUB_REF, GITHUB_EVENT_PATH, GH_TOKEN, empty HOME; PATH with .venv/bin so no test is skipped), reruns the reviewers' scripts, opens the PR with `aisignoff pr-body --model ... --responsible blhackslash` (G3, H unticked, A0). PR-signoff stays red until H is ticked: expected.
Reviews: fresh Opus agents and GPT Sol/Astra via `codex exec -m gpt-6.2-sol|gpt-6.3-astra -c model_reasoning_effort='"high"' --dangerously-bypass-approvals-and-sandbox --skip-git-repo-check -o report.md - < prompt` (OpenAI's content filter once stopped a run: `codex exec resume <session id> "write the report"`). The brief gives no conclusions; recorded decisions are design, findings must name a file; evidence scripts need a guard and are never run in place from reviews/*-evidence/. Orchestrator only compiles reports, reruns scripts, records at A1 (A2 only if the reviewer's tier >= the writers' tier) with `attest --commit <landing> --finding SEVERITY=PATH`, and opens a review PR. Briefs, reports and scripts are kept in /workspace/python/aisignoff-review/ because /tmp is wiped nightly (~23:00 UTC).
