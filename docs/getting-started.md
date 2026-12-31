# Quick start

This page is for a maintainer who sets up AIsignoff in a repository on GitHub. At the end, every pull request declares its change, CI checks it before the merge, and `aisignoff lint` checks every line of the default branch. On another host, follow the same steps and take the workflow from [Set up CI](ci.md).

## 1. Install

```bash
pipx install aisignoff        # or: uv tool install aisignoff, or: pip install aisignoff
```

AIsignoff needs Linux, Python 3.11 or newer and git 2.34 or newer, and has no other dependencies.

## 2. Set up the repository

On a new branch, in the repository root:

```bash
aisignoff init -g G0 -H H1 --reviewed-by "Jane Doe" --history
```

This writes three files:

- **`SIGNOFF.toml`**, with `[history]` turned on: each line takes the levels of the commit that landed it ([How a line gets its levels](history.md)). Its one annotation, for `**`, declares the lines whose commit declares nothing, such as the whole history before AIsignoff. Here that is "written by a person, tested by Jane Doe". It is a statement of fact: give the levels that are true for your repository.
- **`.github/aisignoff-gate.toml`**, the [gate](gate.md): the rules a pull request must meet. As written, it asks for no tier and no minimum level, and inherits the organisation's default.
- **`AGENTS.md`**, with a pointer for AI agents (step 7), also added to an existing `CLAUDE.md`. Leave it out with `--no-agents-md`.

Check the result:

```bash
aisignoff lint            # every line declared correctly?
aisignoff report --files  # one line per file, with where its levels come from
```

Commit the files and land them in a pull request of their own, declared like any other (step 5). The check reports them as a [protected change](protection.md): from now on, a change of `SIGNOFF.toml` or the gate file is a maintainer's decision.

## 3. Configure GitHub

1. *Settings → General → Pull Requests*: set the default commit message of merge commits and of squash commits to **Pull request title and description**, so that the description lands in git. Turn off rebase merging: with it, each commit of the branch would own its lines, and the description would declare nothing.

    The message that lands is the text in the merge box, which can hold an older text than the description. After you edit the description, reload the pull request page before you merge and read the message in the box ([The merge box held an older description](fixing.md#the-merge-box-held-an-older-description)).

2. Give `SIGNOFF.toml` and `.github/aisignoff-gate.toml` a code owner, and require code owner review in the branch protection of the default branch ([Who writes what](signoff-toml.md#who-writes-what)).

## 4. Check it in CI

Copy the example workflow, set its `AISIGNOFF_VERSION` to the release you installed, and land it in a pull request:

```bash
mkdir -p .github/workflows
curl -sSfL -o .github/workflows/signoff.yml \
  https://raw.githubusercontent.com/industrial-math/aisignoff/main/examples/workflows/signoff-lint.yml
```

It runs `aisignoff lint` on every push to the default branch, and on every pull request also `aisignoff check-pr`, the check before the merge. Then require its check in the branch protection of the default branch: the job *lint*, shown on a pull request as *aisignoff / lint*. [Set up CI](ci.md) has the other workflows (reports, badges, the protection check) and the setup for other hosts.

## 5. Declare a pull request

Each pull request declares its change in its description: the generation, and the human review of the person who signs off.

```text
AI-Generation: G3
Assisted-by: Claude Opus 6 (Anthropic) [effort=high]
Human-Review: H1
Reviewed-by: Jane Doe
```

`aisignoff pr-body` prints the repository's pull request template to fill in, with boxes instead of key lines ([Pull request descriptions](history.md#pull-request-descriptions)). When the pull request lands, its merge or squash commit carries the description and owns the lines it changed. [Declare a pull request](pull-requests.md) has the details.

## 6. Record an AI review

An independent AI reviewer adds its review to the pull request's branch before the merge, with its report:

```bash
aisignoff attest --self -a A2 --findings minor --to reviews/pull14.toml \
    --ai-reviewed-by "GPT Sol 6.2 (OpenAI) [effort=high]" --report reviews/pull14.md
```

The record holds one entry per file of the change, with the content that was reviewed. [Record a review](record-a-review.md) has the steps, also for a person's review and for a review of code that has already landed.

## 7. Point AI agents to the rules

`init` wrote a pointer for AI agents into `AGENTS.md`, between the markers `<!-- aisignoff:begin -->` and `<!-- aisignoff:end -->`. It tells an agent to run `aisignoff guide`, which prints the rules for this repository at the release its CI pins. To add the pointer later, such as to a `CLAUDE.md` created since, or to refresh it after an upgrade:

```bash
aisignoff guide --agents-md
```

[Work with AI agents](agents.md) says what an agent may declare, and what it must leave to a person.

## Without pull requests

A repository that isn't developed through pull requests, such as a folder of results or a paper, can declare whole files in `SIGNOFF.toml` instead: leave out `--history`, and declare folders and globs with `aisignoff annotate`. Nothing ties such declarations to a commit or a review record, and there is no gate: the results are marked *static* ([Annotations and static mode](files.md)).
