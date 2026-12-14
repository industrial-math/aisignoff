# Quick start

## Install

```bash
pipx install aisignoff        # or: uv tool install aisignoff, or: pip install aisignoff
```

aisignoff needs Python 3.11 or newer and git 2.34 or newer, and has no other dependencies.

## 1. Set up the repository

In the repository root:

```bash
aisignoff init -g G0 -H H1 --reviewed-by "Jane Doe" --history
```

This writes:

- **`SIGNOFF.toml`**, with `[history]` turned on and one annotation for `**`: the declaration of lines whose commit declares nothing, such as the history before aisignoff. Here: written by a person, tested.
- **`.github/aisignoff-gate.toml`**, the [gate](gate.md): the rules a pull request's declaration must meet.
- **A section in `AGENTS.md`** (and `CLAUDE.md` if it exists) that points AI agents to `aisignoff guide`.

Then, on GitHub:

1. *Settings → General → Pull Requests*: set the default commit message of merge and squash commits to **Pull request title and description**, so that a description lands in git. Don't allow rebase merging.
2. Give `SIGNOFF.toml` and the gate file a code owner, and require their review, so that a change to them needs a person ([Who writes what](signoff-toml.md#who-writes-what)).

Check the result:

```bash
aisignoff lint            # fails if any line lacks a valid declaration
aisignoff report --files  # one line per file, with where its levels come from
```

## 2. Check it in CI

Copy the lint workflow and require its check in the branch protection of the default branch:

```bash
mkdir -p .github/workflows
curl -sSfL -o .github/workflows/signoff.yml \
  https://raw.githubusercontent.com/industrial-math/aisignoff/main/examples/workflows/signoff-lint.yml
```

It runs `lint` on pushes, and on pull requests also [the check before the merge](pull-requests.md), which fails a pull request whose description is incomplete or outside the gate. See [CI and workflows](ci.md) for the other workflows.

## 3. Declare a pull request

Each pull request declares its change in its description, as "Key: value" lines or with the boxes of a [pull request template](history.md#pull-request-descriptions):

```
AI-Generation: G3
Assisted-by: Claude Opus 6 (Anthropic) [effort=high]
Human-Review: H1
Reviewed-by: Jane Doe
```

A description declares generation and human review only. `aisignoff pr-body` prints the repository's template to fill in. When the pull request lands, its merge or squash commit owns the lines it changed, with these levels ([How a line gets its levels](history.md)).

## 4. Record a review

An independent AI review goes into the review folder. The reviewer of a pull request adds it to the pull request's branch, with the report, before the merge:

```bash
aisignoff attest --self -a A2 --findings minor --to reviews/pull14.toml \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high], reviews/pull14.md"
```

The record has one entry per file of the change, with the file's content as it was reviewed. A later change of a reviewed file fails the check until the file is reviewed again and recorded with `attest --self`, which replaces the old entries ([A `self` record and the branch](reviews.md#a-self-record-and-the-branch)). `attest --self` lists the files it recorded; a reviewer who read only part of the change names its files, and the others have no AI review.

A review of code that has landed goes into a pull request of its own: `aisignoff attest --commit 6686c01 -a A2 …` names the merge or squash commit it reviewed.

A person's review after the merge goes into `SIGNOFF.toml`: `aisignoff attest src/solver.py -H H2 --reviewed-by "Jane Doe"`. See [Reviews](reviews.md).

## AI agents

The section `init` adds to `AGENTS.md` tells agents to run `aisignoff guide --role dev` before committing and `aisignoff guide --role review` to review a change. Run the relevant guide before starting work to see the target base's settings and gate alongside the instructions for the installed release. If the briefing reports a mismatch with the [CI pin](ci.md#the-version-pin), use that release and rerun the guide. For a different pull request target, pass `--base REV`. See [`guide`](commands.md#guide) for how it selects the default base and reports an unknown pin.

## Without pull requests

A repository that isn't developed through pull requests can declare whole files in `SIGNOFF.toml` instead: leave out `--history`, and declare folders and globs with `aisignoff annotate`. Such declarations are self-declared: nothing checks them against history, and there is no gate ([Static mode](files.md)).
