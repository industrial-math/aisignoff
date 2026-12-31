# Set up CI

This page is for maintainers who run AIsignoff in CI. At the end your repository checks what has landed on every push, checks each pull request's declaration before the merge, and runs the same pinned release everywhere.

Two commands do the checking:

- **`aisignoff lint`** checks the declarations of what is in the checkout. Run it on pushes, pull requests and merge queues.
- **[`aisignoff check-pr`](pull-requests.md)** checks a pull request before the merge: its description, files and review records. It gives two results, Candidate and Protection, which a host can require separately ([Protect policy and check inputs](protection.md)).

Installing AIsignoff doesn't change what your host requires. Choose the required checks, and who may bypass them, on the host.

## Check what has landed

```yaml
name: aisignoff

on:
  push:
    branches: [main]
  pull_request:
  merge_group:        # with a merge queue

permissions:
  contents: read

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0   # the whole history, for [history]
      - uses: actions/cache/restore@v6   # the blame cache: see cache.md
        with:
          path: .git/aisignoff
          key: aisignoff-${{ github.sha }}
          restore-keys: aisignoff-
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
      - run: pip install "aisignoff==0.68.1"
      - run: aisignoff lint
        env:
          GH_TOKEN: ${{ github.token }}   # the gate reads the organisation's default through GitHub's API
      - if: ${{ !cancelled() && github.event_name == 'push' }}   # only the default branch's runs save it
        uses: actions/cache/save@v6
        with:
          path: .git/aisignoff
          key: aisignoff-${{ github.sha }}
```

- **History.** With `[history]`, check out the whole history (`fetch-depth: 0`): AIsignoff works out each line from it and needs the default branch to tell which lines have landed. A shallow clone stops with exit code `2`. Without `[history]`, a shallow checkout is enough.
- **The cache.** The two cache steps keep the [blame cache](cache.md) from run to run, so a run blames only the commits since the last one. Only the default branch's runs save it, so no pull request can change what a later run reads.
- **The result** is the exit code: `0` passes, `1` is a missing or invalid declaration, `2` means the check couldn't run, `3` is a bug in AIsignoff ([contract 6.2](contract.md#62-exit-codes)). `lint --strict` also fails on warnings, such as an annotation that matches no file.

On a pull request, `lint` shows the branch's lines, but their declaration is the description, which `lint` doesn't read. Add the check of the pull request below.

## The version pin

Pin the release CI installs, so that a new release can't change your check unannounced, and raise the pin on purpose. Use the same release in every workflow and in the [pre-commit hook](#pre-commit).

`aisignoff guide` tells agents and people which release CI uses. It reads a GitHub Actions variable named `AISIGNOFF_VERSION`:

1. In the repository or organisation settings, go to **Secrets and variables → Actions → Variables** and add `AISIGNOFF_VERSION`, such as `0.66.2`. Give the repository access to an organisation variable.
2. Install that version in the workflows. A reusable workflow takes it as an input:

    ```yaml
    with:
      aisignoff-version: ${{ vars.AISIGNOFF_VERSION }}
    ```

The guide looks for the repository's variable first and for the organisation's when GitHub answers 404. It uses `gh` or `GH_TOKEN` / `GITHUB_TOKEN`, with read access to Actions variables. If the variable is missing or can't be read, the guide says that the pin is unknown and why. If it differs from the installed release, the guide warns and still exits `0`. The guide compares with the variable only, so keep it and the workflows' installation in step. Dependabot doesn't update it.

## Pull requests

The check of a pull request needs, from the host and not from the proposal:

- the **target**: the landing branch's name and its tip, freshly fetched;
- the **topic**: the tip of the pull request's branch, fetched independently of any merge preview;
- the **description** and the **author**, exactly as the host has them;
- a clean checkout of the topic with its whole history, or the merge preview of the two, named with `--preview-topic`.

Run it on every change of the target, the topic and the description. On the host:

- **Require the branch to be up to date** before merging, so that the topic contains the target that was checked.
- **Let the description land.** Set the default message of merge and squash commits to **Pull request title and description**, and disable rebase merging. The description is the declaration only if it becomes the landing commit's message.
- **Check only pull requests into the default branch.** A pull request into another branch lands nothing there; with `branches: [main]` under `pull_request`, the check runs once it is retargeted ([Stacked pull requests](pull-requests.md#stacked-pull-requests)).
- **Treat a missing result as a failure.** An error in the command line gives exit code `2` and no JSON. A workflow that reads `proposal.json` fails both results when it is missing or empty.
- **Treat the description as data.** Pass it through a file, never through a shell command line.

### GitHub

[`signoff-proposal.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-proposal.yml) is the whole workflow. One job evaluates the proposal, and the jobs **Candidate** and **Protection** each show one result, so that a ruleset can require them separately. It needs `contents: read` and `pull-requests: read`, and `edited` among the event types next to `opened`, `synchronize` and `reopened`. Its central step:

```yaml
      - uses: actions/checkout@v7
        with:
          ref: refs/pull/${{ github.event.pull_request.number }}/head
          fetch-depth: 0
          persist-credentials: false
      - name: Evaluate the proposal
        env:
          GH_TOKEN: ${{ github.token }}
          GIT_HOST: github
        run: |
          BASE_REF=$(jq -er .pull_request.base.ref "$GITHUB_EVENT_PATH")
          BASE_SHA=$(jq -er .pull_request.base.sha "$GITHUB_EVENT_PATH")
          TOPIC_SHA=$(jq -er .pull_request.head.sha "$GITHUB_EVENT_PATH")
          AUTHOR=$(jq -er .pull_request.user.login "$GITHUB_EVENT_PATH")
          jq -jr '.pull_request.body // ""' "$GITHUB_EVENT_PATH" > "$RUNNER_TEMP/description.md"
          aisignoff check-pr --base "$BASE_SHA" --landing-branch "$BASE_REF" --topic "$TOPIC_SHA" \
            --declare-from "$RUNNER_TEMP/description.md" --author "$AUTHOR" > proposal.json || true
```

The example also fetches the target and the topic, verifies that they are the event's, and checks that the JSON is complete. Do the same in a workflow of your own.

!!! warning "The merge box can hold an older text"
    The check runs again when the description is edited, but the commit that lands carries the text in the merge box, which can be older than the description. Reload the pull request page before you merge, or merge with `gh pr merge --body-file` or auto-merge. If an older text lands, `lint` fails on the default branch: [The merge box held an older description](fixing.md#the-merge-box-held-an-older-description) has the safe ways and the repair.

On GitHub, `$GITHUB_SHA` of a `pull_request` run is the merge preview GitHub made, not the topic. `check-pr` refuses it as `--topic`: pass `github.event.pull_request.head.sha`. To keep the preview checked out, pass the topic as both `--topic` and `--preview-topic`; the check verifies that the preview has the target and the topic as its parents and the topic's tree. [`signoff-lint.yml`](#example-workflows) does that, as one step next to `lint`: it fails on Candidate and shows Protection as a notice.

### GitLab, Forgejo and other hosts

The command is the same. One job writes the JSON, and two jobs read `.candidate.status` and `.protection.status` from it ([Evaluating a proposal](protection.md#evaluating-a-proposal)). The values come from the host:

| Value | Forgejo and Gitea Actions | GitLab, in a merge request pipeline |
|---|---|---|
| `GIT_HOST` | `forgejo` or `gitea` | `gitlab`, with `--protect-path .gitlab-ci.yml` |
| `--landing-branch` | the event file, as on GitHub | `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` |
| `--base` | the event file, as on GitHub | the fetched tip of that branch |
| `--topic` | the event file, as on GitHub | `CI_COMMIT_SHA`, without merged results pipelines |
| the description | the event file, as on GitHub | the API: `CI_MERGE_REQUEST_DESCRIPTION` cuts off a long text |
| `--author` | the event file, as on GitHub | the merge request's author, from the API |

A missing `--base`, `--topic`, `--author` or description, or a blank author, gives both results `2`, so a variable that isn't set can't weaken the check.

The organisation's default gate is read from GitHub. On another host, give the repository a gate file of its own with `inherit = false`, or sign `gh` in to that host ([The rules file](gate.md#the-rules-file)).

### Merge queues

Add `merge_group:` to the triggers of the `lint` workflow: the queue's run checks the commit that lands, with its final message. On GitHub Actions, AIsignoff recognises a queue's run by its ref (`gh-readonly-queue/…`) and reads `HEAD` as landed. In another host's queue, run `aisignoff lint --landed` on the commit that will land. Neither replaces the check of the pull request ([Merge queues](pull-requests.md#merge-queues)).

## Releases

`--landed` reads `HEAD`'s first-parent history as the default branch's. Use it for a release built from the default branch:

```bash
aisignoff report --landed --json > aisignoff-report.json
```

On a release or maintenance branch of its own, a merge that brings the branch up to date with the default branch owns the lines it brings in, and needs a declaration like any commit.

## pre-commit

```yaml
repos:
  - repo: https://github.com/industrial-math/aisignoff
    rev: v0.68.1   # the same version as in your workflows
    hooks:
      - id: aisignoff-lint
```

The hook checks the whole repository, not only the staged files, because an annotation can change the declaration of files elsewhere. Keep `rev` at the version your workflows pin: an older hook refuses newer `SIGNOFF.toml` features.

## Other CI systems

Anything that runs Python works the same way: install the pinned release, check out the whole history, run `aisignoff lint`, and read the exit code. For checks of your own, `aisignoff report --json` gives every file's declaration in a [stable format](report.md#json-output).

Away from GitHub, nothing fetches the organisation's default unless `gh` is signed in to that host. The check then uses the repository's `.github/aisignoff-gate.toml`, or the built-in rules. A repository that must be checked the same way everywhere carries its own rules with `inherit = false`.

## Example workflows

Ready-to-copy files are in [`examples/`](https://github.com/industrial-math/aisignoff/tree/main/examples); each explains itself in its header. They pin their own version, which isn't part of the [contract](contract.md#10-not-covered).

| File | What it does |
|---|---|
| [`signoff-lint.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-lint.yml) | `lint` on pushes, pull requests and merge queues; the folder tree in the job summary; the [folder report](report.md#the-interactive-report) as an artifact; `check-pr` on pull requests, also when the description is edited |
| [`signoff-proposal.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-proposal.yml) | the check of a pull request, with Candidate and Protection as separate jobs |
| [`signoff-badges.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-badges.yml) | the checks of `signoff-lint.yml`, plus [badges](report.md#badges) committed to a `badges` branch on pushes to `main` |
| [`signoff-pr-diff.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-pr-diff.yml) | `aisignoff diff` of a pull request, with its description, in the job summary |
| [`signoff-pr-files.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-pr-files.yml) | the declarations of the files a pull request changes, in the job summary and as annotations in *Files changed* |
| [`signoff-release.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-release.yml) | attaches the summary, `report --json` and the folder report to each GitHub release |
| [`signoff-pages.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-pages.yml) | publishes the folder report to GitHub Pages (for repositories without another Pages site) |
| [`signoff-request.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-request.yml) with the issue form [`ISSUE_TEMPLATE/signoff-request.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/ISSUE_TEMPLATE/signoff-request.yml) | turns an issue into a pull request that changes `SIGNOFF.toml` ([below](#signoff-requests-from-issues)) |
| [`pre-commit-config.yaml`](https://github.com/industrial-math/aisignoff/blob/main/examples/pre-commit-config.yaml) | runs `aisignoff lint` before each commit |

Pick **one** of `signoff-lint.yml` and `signoff-badges.yml`; the others add to either. The pull request workflows only read the repository and never fail on their own, so they also work for pull requests from forks. To adapt them:

- **Default branch:** change `branches: [main]` (and `refs/heads/main` in `signoff-badges.yml`) if yours is called differently.
- **Version:** `AISIGNOFF_VERSION` in each file pins the release it installs.
- **Badge weight:** `WEIGHT: lines` in `signoff-badges.yml` weights each file by its lines.

## Signoff requests from issues

For people who'd rather not edit TOML or use git, an issue form and a workflow turn plain answers into a pull request, without AI.

### Set it up

1. Copy [`examples/ISSUE_TEMPLATE/signoff-request.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/ISSUE_TEMPLATE/signoff-request.yml) to `.github/ISSUE_TEMPLATE/` and [`examples/workflows/signoff-request.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-request.yml) to `.github/workflows/`.
2. Allow it to open pull requests: *Settings → Actions → General → Workflow permissions* → **Allow GitHub Actions to create and approve pull requests**, or let it act as [your own app](#your-own-bot-account).
3. Set `DISPATCH_WORKFLOWS` in the workflow to the file name of your lint workflow (`signoff-lint.yml` by default). That workflow needs `workflow_dispatch:` among its triggers and the `pull-request` input of `signoff-lint.yml`, which checks the description. The request workflow refuses to start one without that input (`signoff-badges.yml`), since it would pass before the requester signed off, and reports an error.

### Use it

Someone with write access opens an issue with the form **Signoff: declare or attest files** and picks one of three things to record:

| Choice | Written with | Fields |
|---|---|---|
| Declare files | [`aisignoff annotate`](commands.md#annotate) | paths, the generation and human review and their names (the annotation's AI review is A0) |
| Raise the review of files | [`aisignoff attest`](commands.md#attest) (needs `[history]`) | paths and the human review |
| Correct a commit | a [`[[commits]]`](signoff-toml.md#commits) entry (needs `[history]`) | the commit, and the generation or human review to correct |

The form records no AI review: with `[history]`, the reviewer adds a record file in a pull request of its own ([Record a review](record-a-review.md)).

The workflow writes the change on the branch `signoff-request/issue-<n>` and opens a pull request. It refuses, with a comment on the issue, a declaration that is incomplete or below the [minimum levels](gate.md#minimum-levels), a path that doesn't exist, and a change after which `lint` fails where it passed before. Editing the issue runs it again and updates the pull request.

The pull request's description comes from the repository's template, else the organisation's default, else key lines. It holds the change as a diff and `Closes #<n>` under the first heading, **G0** ticked, since the workflow is a deterministic tool, and `Responsible person: @<requester>`. The requester reviews *Files changed*, ticks their own review and merges. That description declares the change of `SIGNOFF.toml`; the form's answers declare the files.

!!! note "Pull requests that change only SIGNOFF.toml"
    AIsignoff never declares `SIGNOFF.toml` itself, so such a pull request has no lines to declare. Its description still declares the change, and [`check-pr`](pull-requests.md) requires it to be complete: the check stays red until the requester has ticked their review. That is the person's signoff the workflow leaves to them.

Pull requests opened with the workflow's `GITHUB_TOKEN` start no other workflows, apart from `workflow_dispatch` (GitHub's rule against loops). So the workflow starts your lint workflow on the branch and passes the pull request's number as its input `pull-request`. The lint workflow then checks the description, which fails until the requester has ticked their review. When the requester edits the description, the lint workflow's `pull_request` run checks it again (with `edited` among its types).

### Your own bot account

By default the branch, commit and pull request come from `github-actions[bot]`. To use a GitHub App of your own, with its name and avatar:

1. Create a GitHub App (*Settings → Developer settings → GitHub Apps*, for an organisation under its settings) with no webhook and the repository permissions **Contents**, **Pull requests** and **Issues**: read and write. Install it on the repositories.
2. Store its App ID as the Actions variable `SIGNOFF_APP_ID` and a private key it generates as the secret `SIGNOFF_APP_PRIVATE_KEY`, on the repository or once for the organisation.

The workflow then gets a token with [`actions/create-github-app-token`](https://github.com/actions/create-github-app-token) and acts as `<app>[bot]`. Its pull requests start your checks like anyone's, so nothing is dispatched by hand, and the setting that lets `GITHUB_TOKEN` open pull requests isn't needed. Without the variable, it falls back to `GITHUB_TOKEN`.

The form's text never reaches a shell: the workflow reads it from the event file, passes it to AIsignoff as separate arguments, and runs no code of the repository.

### An assistant for requests in plain words

An assistant that turns a request in plain words ("I wrote results/convergence/ with Claude Opus, and reran it") into the form's answers, with the Claude API, is maintained in the [industrial-math/agent](https://github.com/industrial-math/agent) repository (`scripts/signoff/`).
