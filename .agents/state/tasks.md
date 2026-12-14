# Tasks

_Generated from tasks.json by `agents`; change tasks with the `agents` MCP server or command, not here._

## todo

- **aisignoff-T1** Protected-settings check: compare against the merge base, not the base tip (model: claude:opus)
  - next: Brief an Opus worker (see decision D2 for the process); needs a new review round afterwards.
- **aisignoff-T2** Independent review of aisignoff 0.46.0 (Astra and/or Opus + Sol) (model: codex:gpt-6.3-astra)
  - next: Ask the user whether to include the protected-settings fix first.
- **aisignoff-T3** Organisation follow-ups after the aisignoff releases
  - next: Remind the user at the next opportunity.

## review

- **aisignoff-T5** Guide: briefing from the base branch's gate, --base, CI pin from an Actions variable (owner: codex:gpt-6.2-sol, model: worker)
  - next: Dispatch to worker (Sol medium) in worktree /tmp/wt/aisignoff-guide, branch claude/guide-current.
- **aisignoff-T7** Plan: make the core logic robust for 1.0 (design, not bugs) (owner: codex-high:gpt-6.3-astra, model: planner-high)

## done

- **aisignoff-T4** Plan: point agents to the current aisignoff information (templates, gate, syntax) (owner: codex:gpt-6.3-astra, model: planner)
- **aisignoff-T6** Refresh the role texts, the one-line AGENTS.md pointer and the skills wording (owner: codex:gpt-6.2-sol, model: worker)
