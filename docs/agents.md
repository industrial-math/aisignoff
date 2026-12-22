# Work with AI agents

This page is for maintainers who let AI agents write or review changes, and for the agents themselves. At the end, your agents read the repository's rules from AIsignoff itself, declare their work in the right place, and leave to people what only people may declare.

AIsignoff gives an agent three things: a **guide** with the rules of this repository and its role, a **description** to fill in (`pr-body`), and the **check** that tells it whether the declaration is complete ([Declare a pull request](pull-requests.md)).

## Point agents at the guide

```bash
aisignoff guide --agents-md   # add a pointer to AGENTS.md (and to CLAUDE.md, if it exists)
aisignoff guide --skills      # write both guides as Claude skills into .claude/skills
```

`--agents-md` writes one paragraph between the markers `<!-- aisignoff:begin -->` and `<!-- aisignoff:end -->`, and replaces it when run again. The paragraph tells agents to use the release that CI pins, to run `aisignoff guide --role dev` before writing and `aisignoff guide --role review` before reviewing, and that a reviewer changes nothing it reviews. Text outside the markers stays as it is. `aisignoff init` writes the same section. `--skills` writes the skills `aisignoff-dev` and `aisignoff-review`: each tells the agent to run the live guide, and carries a snapshot of the guide for when it can't. Run `aisignoff guide --skills` again after an upgrade to refresh the snapshots.

## What the guide tells an agent

```bash
aisignoff guide --role dev      # the agent that writes the change and declares it
aisignoff guide --role review   # the independent AI reviewer
```

Each prints a briefing of this repository, then the instructions for the role. The briefing says:

- which release CI pins, and whether the installed one differs ([Set up CI](ci.md#the-version-pin));
- the target branch and commit it read the settings from;
- where declarations go: the pull request description, each commit message, or `SIGNOFF.toml`;
- the review folder;
- the effective [gate](gate.md): the models it allows, with their efforts and tiers, and the rules by path, each with the file it comes from.

The guide reads the target's rules. A proposal that changes the gate is checked by its own rules: `aisignoff guide --role dev --base HEAD` shows the rules of the committed proposal. The [command reference](commands.md#guide) has the details.

## Name the model

An agent names itself as the gate's ranking names it, with the version, the vendor in parentheses and the effort in square brackets:

```text
Assisted-by: Claude Opus 5.5 (Anthropic) [effort=high]
```

A more exact version than the ranking's matches it: `Claude Opus 5.5` matches an entry for `Claude Opus` version `5`. Name the version that actually ran.

The effort is a setting of the tool that runs the model, which the agent can read but doesn't see in its context:

| Tool | Where the effort is |
|---|---|
| Claude Code | the environment variable `CLAUDE_EFFORT` of the commands it runs |
| Codex | `model_reasoning_effort` in its `config.toml` (in `$CODEX_HOME`, by default `~/.codex/`), or the `-c model_reasoning_effort=...` it was started with |
| any tool | `AISIGNOFF_EFFORT`, set by a workflow or a person |

Without an effort, the model's `default-effort` in the ranking counts, or else its lowest tier. An effort that the ranking doesn't list for the model fails the gate. [Naming a model](gate.md#naming-a-model) has the rules.

## Prepare the description

```bash
aisignoff pr-body --model "Claude Opus 5.5" --effort high > description.md
```

`pr-body` prints the repository's pull request template, or its owner's default, with the box of each `--model` ticked and its effort filled in. Without `--effort`, it takes `AISIGNOFF_EFFORT`, else `CLAUDE_EFFORT`. A model without a box of its own goes into the box **Other:**. Without a template, it prints key lines with `Assisted-by` filled in. Repeat `--model` for several models.

The agent then:

1. ticks exactly one G box: the highest generation of any substantial part of the change;
2. answers the template's other questions;
3. leaves the H boxes, or `Human-Review` and `Reviewed-by`, for the person.

A template with no place for the models (no model boxes, no **Other:** box and no `Assisted-by` line) makes `pr-body --model` print nothing and stop with exit code `2`. Leave out `--model` then, and add the key lines by hand. The [command reference](commands.md#pr-body) has every case.

`aisignoff template` writes AIsignoff's template with one box per model of the ranking, for the organisation's `.github` repository:

```bash
aisignoff template --out .github/PULL_REQUEST_TEMPLATE.md
```

Run it again after the ranking changes.

## Declare in commit messages

Where a commit message declares, the declaration is key lines in its body, after the subject. A commit pushed to the default branch directly declares its own lines this way.

```text
Fix the boundary flux

AI-Generation: G3
Assisted-by: Claude Opus 5.5 (Anthropic) [effort=high]
```

In a pull request, the description declares what lands, and the branch's commits declare nothing. The check compares them in one way only: a branch commit with a higher `AI-Generation` than the description fails it. So an agent that writes `AI-Generation` lines into its commits makes sure the description covers the highest of them. An `Assisted-by` line without its level declares nothing.

## Bots that open pull requests

When an agent opens pull requests through a bot account (a login ending in `[bot]`, or a GitHub App), the description names the human who answers for the change:

```bash
aisignoff pr-body --responsible jane --model "Claude Opus 5.5" > description.md
```

This adds the line `Responsible person: @jane`. Ticked H boxes are then that person's. `--bot` adds the line with a placeholder that fails the check until someone fills it in. Without either option, `pr-body` asks `gh` who it is signed in as and adds the placeholder for a bot.

## Review with an agent

An AI review counts as A1 or above only when it is independent: a new session without the generating conversation. A2 and A3 also need a model other than those that wrote the change. The reviewing agent runs `aisignoff guide --role review`, which tells it how to judge, how to rate findings and how to record the review. Asked only to review, it reports its findings and changes nothing. Recording is a separate step that needs authorisation; [Record a review](record-a-review.md) has the steps.

## What an agent leaves to people

- **The human review.** An agent never ticks an H box and never fills in `Human-Review` or `Reviewed-by`. Only the person who reviewed declares their review.
- **Its own AI review.** An agent that wrote the change doesn't declare an AI review of it anywhere: not in the description, not in a commit message. Its own tests and self-checks are part of generation. A review record that names only a self-check is no AI review.
- **Protected settings.** `SIGNOFF.toml`, the gate file, the ignore-revs file and the host's workflows are [protected](protection.md). An agent proposes changes to them to a person and doesn't make them on its own.
- **Corrections.** A landed declaration that is wrong is corrected by the responsible person ([Fix mistakes](fixing.md)). An agent gives them the commit and the proposed correction.
- **The pull request itself.** An agent opens or merges a pull request only when it is authorised to.
