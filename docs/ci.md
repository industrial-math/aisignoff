# CI and workflows

Two commands do the checks: `aisignoff lint` checks what has landed, and [`aisignoff check-pr`](pull-requests.md)
checks a pull request. The second reports Candidate and Protection as separate results. A repository can
require either or both and configure its own bypass permissions. Review
[Protection of policy and check inputs](protection.md) before you choose. Installing a newer version
does not change the checks your host requires.

These checks help people spot mistakes. They do not prove that the declared review took place or
that the description and result remain unchanged until merge. Rerun after changing the description,
target, topic or applicable policy; use the host's own bypass when appropriate.

## The basic check

`aisignoff lint` exits with `0` when every file (and, with `[history]`, every line) has a valid declaration, `1` when something is missing or invalid (minimum levels are the gate's, checked before the merge), `2` when it couldn't run (a usage or configuration error, a file it can't read, git missing, or older than 2.34 where history is read), and `3` on an internal error, a bug in aisignoff. Run plain lint on pushes and use it to inspect the checkout on pull requests:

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
      - uses: actions/cache/restore@v6   # what git blame found, so that a run only blames the commits since
        with:
          path: .git/aisignoff
          key: aisignoff-${{ github.sha }}
          restore-keys: aisignoff-
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
      - run: pip install "aisignoff==0.66.1"
      - run: aisignoff lint
        env:
          GH_TOKEN: ${{ github.token }}   # the gate reads the organisation's default through GitHub's API
      - if: ${{ !cancelled() && github.event_name == 'push' }}   # only the default branch's runs save it
        uses: actions/cache/save@v6
        with:
          path: .git/aisignoff
          key: aisignoff-${{ github.sha }}
```

Require this check for declarations already in the checkout. Use the pull request check below to require the description that will declare the pending lines. Pin the version, so that a new release can't change your check unannounced, and raise the pin when you update.

With [line-level declarations](history.md), check out the whole history (`fetch-depth: 0`). That also fetches the default branch, which aisignoff needs to tell which lines have landed. Without `[history]`, plain lint can use a shallow checkout. For the check of a pull request, fetch the ancestry needed to verify the sync. The cache steps keep the [blame cache](cache.md) from run to run, which makes `lint` fast on a long history; without them, each run blames the whole history. A pull request's run only restores it, so no pull request can change what a later run reads.

`lint --strict` also fails on warnings: annotations that match no file (for example after a rename), and attestations that can't count. Undeclared reverts and commits that look like pull requests are notes, which never fail.

## The version pin

To advertise the CI pin to `aisignoff guide`, set a GitHub Actions variable named `AISIGNOFF_VERSION` to the release CI installs. In the repository or organisation settings, go to **Secrets and variables → Actions → Variables** and add the variable. Give the repository access to any organisation variable it uses. Workflow maintainers should pass the variable to the reusable workflows' version input.

```yaml
with:
  aisignoff-version: ${{ vars.AISIGNOFF_VERSION }}
```

The guide looks for the repository variable first and tries the organisation variable if GitHub returns HTTP 404. It uses the existing GitHub access through `gh` or `GH_TOKEN` / `GITHUB_TOKEN`. The token needs read access to Actions variables. The guide reports an unknown version if the variable is missing, denied, or unreachable, or if GitHub access is unavailable on the remote host. The comparison uses the variable alone. Keep the workflow's installation and the variable in sync. A mismatch warns and the guide still exits 0.

## Pull requests

Use a clean, full checkout and fetch the actual target tip immediately before the check. The topic must contain that tip. Pass the target as `--base`, its branch as `--landing-branch` and the tip of the pull request's branch as `--topic`. On GitHub, check out the pull request's head, as below, or keep the merge preview and pass the topic as `--preview-topic` too. The preview must have the target and the topic as its parents in that order, and the topic's tree. A stale preview calls for a fresh run.

Keep the check required when the base moves. On GitHub, require branches to be up to date before merging, and rerun after the topic has merged or rebased the target. Recheck description edits as well as topic pushes. Set the default message for merge and squash commits to **Pull request title and description** and disable rebase merging so the description lands in git. A pull request into another branch lands nothing on the default branch: with `branches: [main]` under `pull_request`, the check runs once it is retargeted.

### GitHub

[`signoff-proposal.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-proposal.yml) is the whole workflow: one job evaluates the proposal, and the jobs **Candidate** and **Protection** each show one result, so that a ruleset can require them separately. This is its central step. The job needs `contents: read` and `pull-requests: read`, and `edited` among the event types next to `opened`, `synchronize` and `reopened`.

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

The example also verifies that the fetched refs are those of the event, and that the result is complete. Do the same in a workflow of your own: an error in the command line itself gives exit code `2` and no JSON, so a missing or empty `proposal.json` is a failure of both results. `jq -e '.candidate.status == 0' proposal.json` fails on it. Pass the description through a file, as here, and treat its contents as data. [`signoff-lint.yml`](#example-workflows) runs the same command on the merge preview as one step next to `lint`, fails on Candidate and shows Protection as a notice.

### GitLab, Forgejo and other hosts

The command is the same. One job writes the JSON, and two jobs read `.candidate.status` and `.protection.status` from it, as [shown for any host](protection.md#evaluating-a-proposal). Only the values come from elsewhere:

| Value | Forgejo and Gitea Actions | GitLab, in a merge request pipeline |
|---|---|---|
| `GIT_HOST` | `forgejo` or `gitea` | `gitlab`, with `--protect-path .gitlab-ci.yml` |
| `--landing-branch` | the event file, as on GitHub | `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` |
| `--base` | the event file, as on GitHub | the fetched tip of that branch |
| `--topic` | the event file, as on GitHub | `CI_COMMIT_SHA`, without merged results pipelines |
| the description | the event file, as on GitHub | `CI_MERGE_REQUEST_DESCRIPTION`, or the API: the variable cuts off a long text |
| `--author` | the event file, as on GitHub | the merge request's author, from the API |

If `--base`, `--topic`, `--author` or the description is missing, or the author is blank, both results are `2` on every host, so a variable that isn't set can't weaken the check.

Give the repository a gate file of its own, or sign `gh` in to the host ([Other CI systems](#other-ci-systems)).

### On every host

With a merge queue, add `merge_group:` to the triggers. The queue checks the landed message and lines. Keep the earlier check of claims on the pull request. See [Merge queues](pull-requests.md#merge-queues).

A change of a protected setting gives Protection `1`. Who may land it is for the host to decide: see [Requiring and overriding results](protection.md#requiring-and-overriding-results).

## Releases

`--landed` takes `HEAD`'s first-parent history as the default branch's: use it for a release built from the default branch (`report --landed` for a release's report). On a release or maintenance branch of its own, a merge that brings the branch up to date with the default branch owns the lines it brings in, and needs declaring like any commit.

## Example workflows

Ready-to-copy files are in [`examples/`](https://github.com/industrial-math/aisignoff/tree/main/examples); each explains itself in its header.

| File | What it does |
|---|---|
| [`signoff-lint.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-lint.yml) | `lint` on pushes, pull requests and merge queues; the folder tree in the job summary; the [folder report](report.md#the-interactive-report) as an artifact; `check-pr` on pull requests, also when the description is edited |
| [`signoff-proposal.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-proposal.yml) | the check of a pull request: evaluates the proposal once and reports Candidate and Protection as separate jobs |
| [`signoff-badges.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-badges.yml) | the same check, plus [badges](report.md#badges) committed to a `badges` branch on pushes to `main` |
| [`signoff-pr-diff.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-pr-diff.yml) | `aisignoff diff` of a pull request, with its description, in the job summary |
| [`signoff-pr-files.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-pr-files.yml) | the declarations of the files a pull request changes, in the job summary and as annotations in *Files changed* |
| [`signoff-release.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-release.yml) | attaches the summary, `report --json` and the folder report to each GitHub release |
| [`signoff-pages.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-pages.yml) | publishes the folder report to GitHub Pages (only for repositories without another Pages site) |
| [`signoff-request.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-request.yml) with the issue form [`ISSUE_TEMPLATE/signoff-request.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/ISSUE_TEMPLATE/signoff-request.yml) | turns an issue into a pull request that changes `SIGNOFF.toml` ([below](#signoff-requests-from-issues)) |
| [`pre-commit-config.yaml`](https://github.com/industrial-math/aisignoff/blob/main/examples/pre-commit-config.yaml) | runs `aisignoff lint` before each commit |

Pick **one** of `signoff-lint.yml` and `signoff-badges.yml`; the others add to either. The pull request workflows only read the repository and never fail on their own, so they also work for pull requests from forks. To adapt them:

- **Default branch:** change `branches: [main]` (and `refs/heads/main` in `signoff-badges.yml`) if yours is called differently.
- **Version:** `AISIGNOFF_VERSION` pins the release CI installs. Dependabot doesn't see it.
- **Badge weight:** `WEIGHT: lines` in `signoff-badges.yml` weights each file by its lines.

## Signoff requests from issues

For people who'd rather not edit TOML or use git, an issue form and a workflow turn plain answers into a pull request, without AI:

1. Copy [`examples/ISSUE_TEMPLATE/signoff-request.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/ISSUE_TEMPLATE/signoff-request.yml) to `.github/ISSUE_TEMPLATE/` and [`examples/workflows/signoff-request.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-request.yml) to `.github/workflows/`.
2. Allow it to open pull requests: *Settings → Actions → General → Workflow permissions* → **Allow GitHub Actions to create and approve pull requests** (or let it act as [your own app](#your-own-bot-account)).
3. Set `DISPATCH_WORKFLOWS` in the workflow to the file name of your lint workflow (`signoff-lint.yml` by default). It needs `workflow_dispatch:` among its triggers, which the examples have, and the `pull-request` input of `signoff-lint.yml`, which checks the description: a workflow without it (`signoff-badges.yml`) would pass before the requester signed off, so the request workflow doesn't start it and reports an error.

Someone with write access opens an issue with the form **Signoff: declare or attest files** and picks one of three things to record:

| Choice | Written with | Fields |
|---|---|---|
| Declare files | [`aisignoff annotate`](commands.md#annotate) | paths, the generation and human review and their names (the annotation's AI review is A0) |
| Raise the review of files | [`aisignoff attest`](commands.md#attest) (needs `[history]`) | paths and the human review |
| Correct a commit | a [`[[commits]]`](signoff-toml.md#commits) entry (needs `[history]`) | the commit, the generation or human review to correct (never its AI review) |

An AI review isn't recorded with the form, which has no field for one. With `[history]`, `SIGNOFF.toml` never declares one: it goes into a record file of the review folder, which the reviewer adds in a pull request of its own (`aisignoff guide --role review`). Without `[history]`, an annotation's AI review is written by hand or with `aisignoff annotate -a`.

The workflow writes the change on the branch `signoff-request/issue-<n>` and opens a pull request. aisignoff validates it as on the command line: a declaration that is incomplete or below the [minimum levels](gate.md#minimum-levels), a path that doesn't exist, or a change after which `lint` fails where it passed before is refused with a comment on the issue. Editing the issue runs it again and updates the pull request.

The pull request description comes from the repository's PR template (else the organisation's default from its `.github` repository, else "Key: value" lines): the change as a diff and `Closes #<n>` under the first heading, **G0** ticked, since the workflow is a deterministic tool, and `Responsible person: @<requester>`. The requester reviews *Files changed*, ticks their own review of the change and merges. That description declares the change to `SIGNOFF.toml`, not the files the change declares, which the form's answers do.

!!! note "Pull requests that change only SIGNOFF.toml"
    aisignoff never declares `SIGNOFF.toml` itself, so such a pull request has no lines to declare, but its description still declares the change: [`check-pr`](pull-requests.md) requires it to be complete, so the check stays red until the requester has ticked their review. That is the human signoff the workflow leaves to them.

Pull requests opened with the workflow's `GITHUB_TOKEN` start no other workflows (GitHub's rule against loops), apart from `workflow_dispatch`. That's why the workflow starts your lint workflow on the branch, so its check shows on the pull request. It passes the pull request's number as the input `pull-request`, and the example lint workflow then checks the description, which fails until the requester has ticked their review (a lint workflow without that input is started without it). When the requester edits the description, the description check of the lint workflow's `pull_request` run (enable it, with `edited` among its types) checks it again.

### Your own bot account

By default the branch, commit and pull request come from `github-actions[bot]`. To use a GitHub App of your own instead, with its name and avatar:

1. Create a GitHub App (*Settings → Developer settings → GitHub Apps*, for an organisation under its settings) with no webhook and the repository permissions **Contents**, **Pull requests** and **Issues**: read and write. Install it on the repositories.
2. Store its App ID as the Actions variable `SIGNOFF_APP_ID` and a private key it generates as the secret `SIGNOFF_APP_PRIVATE_KEY` (on the repository, or once for the organisation).

The workflow then gets a token with [`actions/create-github-app-token`](https://github.com/actions/create-github-app-token) and acts as `<app>[bot]`. Its pull requests start your checks like anyone's, so nothing is dispatched by hand, and the repository setting for `GITHUB_TOKEN` to open pull requests isn't needed. Without the variable, it falls back to `GITHUB_TOKEN`. The form's text never reaches a shell: the workflow reads it from the event file and passes it to aisignoff as separate arguments, and runs no code of the repository.

### An assistant for requests in plain words

An assistant that turns a request in plain words ("I wrote results/convergence/ with Claude Opus, and reran it") into the form's answers, with the Claude API, is maintained in the [industrial-math/agent](https://github.com/industrial-math/agent) repository (`scripts/signoff/`).

## pre-commit

```yaml
repos:
  - repo: https://github.com/industrial-math/aisignoff
    rev: v0.66.1   # the same version as in your workflows
    hooks:
      - id: aisignoff-lint
```

The hook checks the whole repository, not only the staged files, because an annotation can change the declaration of files elsewhere. Keep `rev` at the version your workflows pin: an older hook rejects newer `SIGNOFF.toml` features.

## Other CI systems

Anything that runs Python works the same way: install aisignoff, check out the whole history, run `aisignoff lint`, and read the exit code. For your own checks, `aisignoff report --json` gives every file's declaration in a [stable format](compatibility.md).

On a host other than GitHub (GitLab, Forgejo, a server of your own), `check-pr` has no organisation's default unless `gh` is signed in to that host: it checks with the repository's `.github/aisignoff-gate.toml`, or with the built-in rules, and doesn't contact the host ([The rules file](gate.md#the-rules-file)). To avoid depending on an organisation default, set `inherit = false` in the gate file. In a merge queue other than GitHub's, run `lint --landed` on the commit that will land; that does not replace the check of the pull request.

A gate file in the repository (`.github/aisignoff-gate.toml`, with `inherit = false`, or `true` with the organisation's rules as a base) is the robust choice, since it is read from the repository itself. The organisation's default depends on the hosting service: it is fetched from GitHub with `gh` or a token; on another host an inherited default needs `gh` signed in to that host with `gh auth token --hostname`. A repository that must be checked the same way everywhere carries its rules and opts out of inheritance ([The rules file](gate.md#the-rules-file)).
