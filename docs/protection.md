# Protection of policy and check inputs

The separate pull request validation and protection results answer different questions. Candidate validation
checks the proposed files, declarations, reviews and evidence under the proposed configuration.
Protection identifies changes that the repository may reserve to maintainers. A repository can
require both results or use the protection result as an advisory. If it is advisory, a contributor
who can otherwise merge a pull request can change the policy in that pull request; its lower
requirements take effect for the same pull request. Protect the workflow that runs the checks as
well as the repository settings if maintainers are to control policy changes.

This separate-check model differs from the earlier combined binding `lint` workflow. Migrate the
required host checks deliberately; installing a newer executable alone does not configure the host's
required statuses, bypass permissions or trusted workflow.

## Evaluating a proposal

Fetch the current target and topic independently. A trusted integration supplies the landing branch
name and the full object IDs it fetched, plus the exact description and author. With a clean checkout
of the topic, a local inspection looks like:

```bash
aisignoff check-pr --base "$BASE_SHA" --landing-branch main --topic "$TOPIC_SHA" \
  --declare-from description.md --author "$AUTHOR"
```

The JSON has independent `candidate` and `protection` entries, each with a numeric `status` and
diagnostic `output`. `candidate.status` is also the command exit status. A definite protected
change makes Protection `1` without making a valid Candidate fail. A shared-comparison error makes
both results fail. `aisignoff protect --base "$BASE_SHA"` inspects protected changes alone, comparing committed
base and `HEAD`. `check-pr` requires `--topic`: the tip of the pull request's branch, taken from the host rather
than from the checkout. If the checkout is a merge preview, also supply `--preview-topic "$TOPIC_SHA"`, and its
parents and tree are verified. Any other checkout is refused. On GitHub, `$GITHUB_SHA` of a `pull_request` run is the
merge preview and not the topic, so it is refused as `--topic`.
See the [command reference](commands.md#check-pr) for the returned identifiers and error statuses.

For GitLab, Forgejo, or another CI system, the same command can produce one JSON artifact. Fetch
the target and topic, check out the topic, and provide the description and author using that host's
CI variables or API. For example, with `GIT_HOST=forgejo`:

```bash
GIT_HOST=forgejo aisignoff check-pr --base "$BASE_SHA" --landing-branch "$BASE_BRANCH" \
  --topic "$TOPIC_SHA" --declare-from description.md --author "$AUTHOR" > proposal.json || :
jq -e '.candidate.status == 0' proposal.json   # Candidate job
jq -e '.protection.status == 0' proposal.json  # Protection job
```

Run the two `jq` commands as separate jobs after passing them the same `proposal.json` artifact;
do not continue a job when evaluation fails without producing valid JSON. GitLab CI and Forgejo
Actions have different variables and checkout conventions, so adapt the fetch and job configuration
to the host. Required inheritance needs a readable organisation default; optional inheritance may
use only repository rules when no default is available, as described in [The gate](gate.md).

For labels and summaries use `candidate.report` from this same result only when `candidate.status` is
`0`: a rejected claim can still appear in the report. A separate legacy
`report --base` uses the target gate and may disagree with the candidate gate. `guide --base HEAD` can
show an estimate of the committed proposed gate, but does not perform the binding proposal check.

The [example workflow](ci.md#example-workflows) reports Candidate and Protection as separate jobs.
Other hosts can use the same commands in their own CI. A stacked target and a merge-queue group
are not substitutes for checking the change that ultimately lands.

Both results use the same committed candidate and target, selected independently of the proposed
configuration. Fetch the target and topic before checking. Rerun when either changes or when the
description or applicable organisation default changes. The checks help catch mistakes; they do
not prove that a review took place or that the checked description is still current at merge.

## Protected inputs

Protection applies when the target or the candidate uses history mode, including first adoption
and leaving history. When both sides are static or unconfigured, it is not applicable; ordinary
candidate validation still runs. If a necessary mode or file cannot be read, the check reports an
error rather than assuming static mode.

When protection applies, it compares the complete committed `SIGNOFF.toml` file, including comments,
human attestations, corrections and annotations. A change to any part needs an override where the
protection result is required. AI review records in the separate review folder do not become protected
merely because they are reviews. Their validity, placement, freshness, reports and add-only rules
remain part of candidate validation, including when a folder becomes active or moves. A protected
change may accompany code, but an override of protection never authorizes invalid review evidence.
Because review folders are excluded from declarations, candidate validation refuses a review folder
that overlaps `workflows` or `actions` under `.github`, `.gitlab`, `.forgejo` or `.gitea`. It does so
only when the candidate uses history mode. A static-mode candidate with such a folder passes, and the
files in it need no declaration: look at `[review] dir` yourself there.
Custom `GIT_HOST` and `--protect-path` settings do not change this candidate restriction; configure
protection paths appropriate to other host layouts separately.

The comparison also covers the repository gate at `.github/aisignoff-gate.toml`, the default blame
ignore file and configured ignore paths from both sides, plus host-level check inputs selected by the
trusted integration. It compares committed entries without filtering through the candidate's excludes.
Adding, removing, renaming or changing a protected path alongside ordinary files still changes it.
Whether a path is protected does not depend on whether the proposed gate or configuration is valid.
Invalid candidate files are still refused by candidate validation; a protection difference does not
turn that refusal into permission to merge.

If the history-mode target's configuration is readable but a changed candidate `SIGNOFF.toml` is
not, the file is a known protected change. Protection reports that change with `incomplete: true`
because candidate-dependent paths cannot all be discovered, while Candidate reports an input error.
Waiving the known protected change does not validate the unknown inputs. An unreadable target
configuration instead prevents the comparison itself.

## Host paths

The trusted runner sets `GIT_HOST` to select the host directory used for repository-level protection
paths. It defaults to `github` when unset: `github`, `forgejo` and `gitea` select `.github`, `.forgejo`
and `.gitea`. It is a directory selector, not host autodetection or a change to the actual gate lookup:
the aisignoff gate remains `.github/aisignoff-gate.toml`. Set this from the CI environment rather than the proposed configuration. Invalid or empty host
values are errors.

Forgejo and Gitea may use `.github/workflows` when their host-specific workflow directory is absent.
Include the active and fallback workflow paths, including any custom paths configured by the host
administrator. `GIT_HOST` alone does not determine a host's execution paths or ownership rules.

For other repository paths that the trusted host actually uses, repeat `--protect-path PATH` with
repository-relative literal paths. Set the list and `GIT_HOST` in CI for the host being used. The built-in GitHub paths include
`.github/workflows`, `.github/actions`, and the documented `CODEOWNERS` locations; Forgejo and
Gitea additionally protect `.github/workflows` and `.github/actions` as fallbacks. The selected
host directory's `workflows` and `actions` paths are always included.
For GitLab, add `--protect-path .gitlab-ci.yml` and any included CI files that the repository uses;
`GIT_HOST=gitlab` alone does not include that root-level file.

## Requiring and overriding results

Where the host supports it, place the candidate check and the protection check in separate required
rulesets. Grant maintainers a pull-request-only bypass for the protection ruleset, leaving candidate
validation and unrelated required checks enforced. A ruleset bypass applies to the ruleset, not to
one particular reason for failure. A repository may instead leave Protection optional. Host bypasses can also waive other checks;
configure the host to match the team's workflow.

A malformed or unreadable target `SIGNOFF.toml` can prevent candidate validation from proving the
continuity of existing evidence. Bypassing protection alone cannot fix that failure. First use a
compatible trusted reader and the documented migration under the old pin where possible. Otherwise,
an independently authorized recovery process must inspect the exact replacement and any loss of
evidence; do not make a candidate-controlled flag into recovery authority.

The PR binding check and a merge queue's landed-tree check are different. Do not rely on a green
landed result as proof that the protected comparison was run for the pull request. Verify the host's
queue behavior separately before making this integration a required check. `check-pr` refuses GitHub
merge-queue context; run it for the pull request and use a separate landed-tree check for the queue.
