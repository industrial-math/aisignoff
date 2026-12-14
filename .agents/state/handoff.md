# Handoff

_Written 2026-12-14T10:58:00+00:00 by claude-code_

# Handoff: aisignoff (written 2026-12-14 by Claude, from the old memory-based setup)

## Where things stand
- `/workspace/python/aisignoff`, GitHub industrial-math/aisignoff, `main` at 0.46.0 (e6d56b5, PR #151). Everything up to 0.46.0 and the reviews #133, #136, #140, #143, #145, #147, #150 is merged. Nothing is running. No worktrees; 33 old local `claude/*` branches exist (all merged or superseded; delete only branches you created).
- The user waits with 1.0. He says "for 1.0" to reviewers so they focus on logic and the contract instead of bugs.
- Release history (details in docs/changelog.md): 0.36 CommonMark grammar + full hashes; 0.37 AI reviews only in record files (`commit = "self"`); 0.38-0.41 the review/check rules were redesigned four times, ending with `self` entry = path + blob compared with the branch tip; 0.42 findings per file; 0.43-0.46 restrictions after reviews (gate file protected, gate judges what the change declares, "take the default branch in first", whole-change level = lowest file).
- Decisions are in D1 (rules) and D2 (process); read both. Contract draft: docs/contract.md; limitations: docs/limitations.md.

## Next
- T1: small fix found by the 0.46 worker (protected-settings check vs merge base). The user was told it goes into the next round unless he objects.
- T2: next neutral review round (brief template and earlier reports in /workspace/python/aisignoff-review/; /tmp is wiped nightly at ~23:00 UTC, commit/push or keep files under /workspace).
- T3: things for the user (org version bump, H boxes, gate-file PR workflow input, template).

## Practical notes
- Tests: `PATH="$PWD/.venv/bin:$PATH" .venv/bin/pytest -q` (~3.5 min; the PATH matters, else 8 tests skip), plus a CI-like run (see D2). Two rounds failed in CI only because of this.
- Run committed evidence scripts only from a copy outside the repo; they fall back to the cwd when their scratch folder is gone.
- Subagents can't write report files into the repo scratch folder; final messages are the report. Extract from task transcripts if needed.
- The agents server's default project is /workspace; pass `project=/workspace/python/aisignoff`. No `.agents/` folder exists in the repo yet; state was created via the MCP tools (check `agents init` impact on AGENTS.md first: that file is a declared file with an aisignoff marker section).
- Old memory notes (long): ~/.claude/projects/-workspace/memory/aisignoff-contract-review-1209.md has every round, PR number and user decision; D1/D2 are the distilled version.
- Matrix: notes room has `[python/aisignoff]` task records T-20261209-1 .. T-20261212-2.
