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
both results fail. `aisignoff protect --base "$BASE_SHA" --landing-branch main --topic "$TOPIC_SHA"`
inspects the protection result alone. A merge preview also needs `--preview-topic "$TOPIC_SHA"`.
See the [command reference](commands.md#check-pr) for the returned identifiers and error statuses.

For labels and summaries use `candidate.report` from this same result only when `candidate.status` is
`0`: a rejected claim can still appear in the report. A separate legacy
`report --base` uses the target gate and may disagree with the candidate gate. `guide --base HEAD` can
show an estimate of the committed proposed gate, but does not perform the binding proposal check.

This is a local evaluation, not a host authorization. The example pilot uses one project root and
a current default target; a stacked target and a merge-queue group are not a substitute for a
binding check of the change that ultimately lands.

Both results must use the same committed candidate and current target, selected independently of
the proposed configuration. A stale target, unknown objects, an unverifiable preview or unreadable
inputs must not become a successful protection result. The host must independently fetch the
target and topic and provide trustworthy current refs. A local Git reference alone cannot prove
that it is current on the host. Refresh both results when the target, topic, description, author,
applicable organisation default, verifier or its configuration changes.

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
the aisignoff gate remains `.github/aisignoff-gate.toml`. A proposed change must not select its own
host directory or trusted watch paths. Invalid or empty host values are errors.

Forgejo and Gitea may use `.github/workflows` when their host-specific workflow directory is absent.
A trusted integration must include all active and fallback workflow paths, including custom paths
configured by the host administrator. `GIT_HOST` alone does not establish a host's actual execution
paths or ownership rules. Verifier scripts, external reusable workflows and publishers outside the
repository need independent protection in their own deployment.

For other repository paths that the trusted host actually uses, repeat `--protect-path PATH` with
repository-relative literal paths. Both the list and `GIT_HOST` must come from the trusted runner,
not from a candidate-controlled workflow or configuration. The built-in GitHub paths include
`.github/workflows`, `.github/actions`, and the documented `CODEOWNERS` locations; Forgejo and
Gitea additionally protect `.github/workflows` and `.github/actions` as fallbacks. The selected
host directory's `workflows` and `actions` paths are always included.

## Requiring and overriding results

Where the host supports it, place the candidate check and the protection check in separate required
rulesets. Grant maintainers a pull-request-only bypass for the protection ruleset, leaving candidate
validation and unrelated required checks enforced. A ruleset bypass applies to the ruleset, not to
one particular reason for failure. Verify the actual bypass scope, actor permissions, status source,
overlapping rules and audit trail on the intended host; a broadly scoped bypass can also waive other
checks or skip a merge queue. Candidate and protection results must refer to the same current
proposal and trusted policy. A green check attached to an old commit does not prove that the current
description or inherited policy was checked.

A malformed or unreadable target `SIGNOFF.toml` can prevent candidate validation from proving the
continuity of existing evidence. Bypassing protection alone cannot fix that failure. First use a
compatible trusted reader and the documented migration under the old pin where possible. Otherwise,
an independently authorized recovery process must inspect the exact replacement and any loss of
evidence; do not make a candidate-controlled flag into recovery authority.

The PR binding check and a merge queue's landed-tree check are different. Do not rely on a green
landed result as proof that the protected comparison was run for the pull request. Verify the host's
queue behavior separately before making this integration a required check.
