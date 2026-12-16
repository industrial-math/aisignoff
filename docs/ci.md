# CI and workflows

The examples on this page show the existing combined binding `lint` workflow. The separate
candidate and protection results have different policy and override behavior: see [Protection of
policy and check inputs](protection.md). Keep the combined check required while migrating; installing
a release alone does not establish a trusted evaluator or configure required host checks.

An [advisory pilot](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-proposal-advisory.yml)
shows one local evaluation with both results. It **does not publish required statuses** and is not
a replacement for a required check. Its 0.56.0 pin requires that release to be published before use.
The trusted evaluator is installed outside the proposed checkout;
the proposal is inspected as data. The hosting service must still ensure freshness and trusted
status publication before the split results can be relied on for merge enforcement.
GitHub commit statuses are keyed to a commit, not a particular pull request body or inherited
policy. Re-fetching just before publication narrows a race but does not make the check and merge
atomic, and two pull requests can share a head commit. A production integration must address those
cases and verify its publisher and effective bypass permissions on the host. A `pull_request_target`
workflow runs with the target's trust; never execute proposed scripts, build files or dependencies
there. The example uses read-only permissions and is for observation only.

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
      - run: pip install "aisignoff==0.56.0"
      - run: aisignoff lint
        env:
          GH_TOKEN: ${{ github.token }}   # the gate reads the organisation's default through GitHub's API
      - if: ${{ !cancelled() && github.event_name == 'push' }}   # only the default branch's runs save it
        uses: actions/cache/save@v6
        with:
          path: .git/aisignoff
          key: aisignoff-${{ github.sha }}
```

Require this check for declarations already in the checkout. Use the binding pull request check below to require the description that will declare the pending lines. Pin the version, so that a new release can't change your check unannounced, and raise the pin when you update.

With [line-level declarations](history.md), check out the whole history (`fetch-depth: 0`). That also fetches the default branch, which aisignoff needs to tell which lines have landed. Without `[history]`, plain lint can use a shallow checkout. For binding pull request checks, fetch the ancestry needed to verify the sync. The cache steps keep the [blame cache](cache.md) from run to run, which makes `lint` fast on a long history; without them, each run blames the whole history. A pull request's run only restores it, so no pull request can change what a later run reads.

`lint --strict` also fails on warnings: annotations that match no file (for example after a rename), and attestations that can't count. Undeclared reverts and commits that look like pull requests are notes, which never fail.

## The version pin

To advertise the CI pin to `aisignoff guide`, set a GitHub Actions variable named `AISIGNOFF_VERSION` to the release CI installs. In the repository or organisation settings, go to **Secrets and variables → Actions → Variables** and add the variable. Give the repository access to any organisation variable it uses. Workflow maintainers should pass the variable to the reusable workflows' version input.

```yaml
with:
  aisignoff-version: ${{ vars.AISIGNOFF_VERSION }}
```

The guide looks for the repository variable first and tries the organisation variable if GitHub returns HTTP 404. It uses the existing GitHub access through `gh` or `GH_TOKEN` / `GITHUB_TOKEN`. The token needs read access to Actions variables. The guide reports an unknown version if the variable is missing, denied, or unreachable, or if GitHub access is unavailable on the remote host. The comparison uses the variable alone. Keep the workflow's installation and the variable in sync. A mismatch warns and the guide still exits 0.

## Pull requests

For a binding pull request check, use a clean, full checkout and fetch the actual target tip immediately before the check. The topic must contain that tip. When checking GitHub's merge preview, also fetch the pull request head ref. Pass the target as `--base` and the topic as `--preview-topic`. The two commits must be the preview's parents in that order, and the preview's tree must equal the topic's tree. A stale preview calls for a fresh run or a fresh preview. A local preview attached to the default branch uses its matching `origin` tracking ref as the target when that ref contains `--base`; fetch that ref from the actual target first. For a manually constructed preview, detach at the fetched target before merging the topic.

Keep the check required when the base moves. On GitHub, require branches to be up to date before merging, and rerun after the topic has merged or rebased the target. Recheck description edits as well as topic pushes. Set the default message for merge and squash commits to **Pull request title and description** and disable rebase merging so the description lands in git.

### Update a reusable workflow

In the workflow that runs the pull request check, keep the full checkout and use the following step. A workflow called from this repository's `.github/workflows/file-signoff.yml` can use the same step. Add `edited` to the caller's pull request event types alongside `opened`, `synchronize` and `reopened`. Give the job `contents: read` and `pull-requests: read`, and install aisignoff 0.50 or later before running it.

```yaml
      - name: Check the pull request's declaration
        if: github.event_name == 'pull_request'
        env:
          PR: ${{ github.event.pull_request.number }}
          GH_TOKEN: ${{ github.token }}
        run: |
          PR_DATA="$RUNNER_TEMP/aisignoff-pr.json"
          gh api "repos/$GITHUB_REPOSITORY/pulls/$PR" > "$PR_DATA"
          BASE=$(jq -er .base.ref "$PR_DATA")
          AUTHOR=$(jq -er .user.login "$PR_DATA")
          jq -r '.body // ""' "$PR_DATA" > "$RUNNER_TEMP/description.md"
          # Fetch target and topic separately from the preview. Keep the event's preview on PR runs.
          git fetch origin "+refs/heads/$BASE:refs/remotes/origin/$BASE" \
            "+refs/pull/$PR/head:refs/aisignoff/topic"
          if [ "$(git rev-parse refs/aisignoff/topic)" != "$(jq -er .head.sha "$PR_DATA")" ]; then
            echo "The pull request changed while fetching it. Run the check again." >&2
            exit 1
          fi
          aisignoff lint --declare-from "$RUNNER_TEMP/description.md" --author "$AUTHOR" \
            --base "origin/$BASE" --preview-topic refs/aisignoff/topic
```

For a dispatched check, the [lint example](#example-workflows) fetches and checks out `refs/pull/N/merge` after reading the pull request. It checks the same current target and independently fetched topic. Pass the description through a file as above. Treat its contents as data.

With a merge queue, add `merge_group:` to the triggers. The queue checks the landed message and lines. Keep the earlier check of claims on the pull request. See [Merge queues](pull-requests.md#merge-queues).

Maintainers can commit protected settings directly or authorize a maintenance pull request with `--allow-protected-change`. Keep scope, mode, attribution, review-folder and gate changes in maintenance pull requests of their own. See [what the check reads](pull-requests.md#what-it-checks).

## Releases

`--landed` takes `HEAD`'s first-parent history as the default branch's: use it for a release built from the default branch (`report --landed` for a release's report). On a release or maintenance branch of its own, a merge that brings the branch up to date with the default branch owns the lines it brings in, and needs declaring like any commit.

## Example workflows

Ready-to-copy files are in [`examples/`](https://github.com/industrial-math/aisignoff/tree/main/examples); each explains itself in its header.

| File | What it does |
|---|---|
| [`signoff-lint.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-lint.yml) | `lint` on pushes, pull requests and merge queues; the folder tree in the job summary; the [folder report](report.md#the-interactive-report) as an artifact; the check of the pull request's description, also when it is edited |
| [`signoff-proposal-advisory.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-proposal-advisory.yml) | advisory split-check pilot; not a required status or an authorization mechanism |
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
    aisignoff never declares `SIGNOFF.toml` itself, so such a pull request has no lines to declare, but its description still declares the change: [`lint --declare-from`](pull-requests.md) requires it to be complete, so the check stays red until the requester has ticked their review. That is the human signoff the workflow leaves to them.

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
    rev: v0.56.0   # the same version as in your workflows
    hooks:
      - id: aisignoff-lint
```

The hook checks the whole repository, not only the staged files, because an annotation can change the declaration of files elsewhere. Keep `rev` at the version your workflows pin: an older hook rejects newer `SIGNOFF.toml` features.

## Other CI systems

Anything that runs Python works the same way: install aisignoff, check out the whole history, run `aisignoff lint`, and read the exit code. For your own checks, `aisignoff report --json` gives every file's declaration in a [stable format](compatibility.md).

On a host other than GitHub (GitLab, Forgejo, a server of your own), legacy binding `lint` has no organisation's default unless `gh` is signed in to that host: it checks with the repository's `.github/aisignoff-gate.toml`, or with the built-in rules, and doesn't contact the host ([The rules file](gate.md#the-rules-file)). Separate `check-pr` instead fails closed if a remote identifies an organisation whose inherited default cannot be read or verified absent. To avoid depending on an organisation default, the candidate gate can set `inherit = false`. Pass the merge request's description with `--declare-from`, and the base branch with `--base`, as the GitHub workflows do. In a merge queue other than GitHub's, run `lint --landed` on the commit that will land; that check does not replace the split pull request comparison.

A gate file in the repository (`.github/aisignoff-gate.toml`, with `inherit = false`, or `true` with the organisation's rules as a base) is the robust choice, since it is read from the repository itself. The organisation's default depends on the hosting service: it is fetched from GitHub with `gh` or a token; on another host an inherited default needs `gh` signed in to that host with `gh auth token --hostname`. A repository that must be checked the same way everywhere carries its rules and opts out of inheritance ([The rules file](gate.md#the-rules-file)).
