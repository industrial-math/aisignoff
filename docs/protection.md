# Protect policy and check inputs

This page is for maintainers who want to decide themselves who may change a repository's signoff policy. At the end you know which files aisignoff counts as protected, how the check reports a change of them, and how to make the host require that result.

A pull request is judged by the configuration and the gate it brings ([The gate](gate.md)). So a pull request that lowers the requirements is judged by the lower ones. aisignoff doesn't stop that on its own: it reports such a change as a separate result, **Protection**, and the host decides who may land it.

## Two results

`aisignoff check-pr` prints two results for the same comparison of the target and the proposal:

- **Candidate** checks the proposal: its files, declarations, records and rules, by its own configuration. Its status is the exit code.
- **Protection** says whether the proposal changes a protected input. It doesn't judge whether the change is valid: Candidate does that.

Each is `0`, `1` or `2`. A protected change gives Protection `1` and leaves Candidate as it is, so a valid change of the policy passes Candidate. A problem with the inputs both read, such as a missing revision or description, gives both `2`. A stale or uncommitted proposal gives Candidate `1` and Protection `2`. The [contract](contract.md#68-the-check-of-a-pull-request) has the table for every case.

`aisignoff protect --base REV` compares the protected inputs alone, between `REV` and `HEAD`, without the rest of the check ([`protect`](commands.md#protect)).

## Evaluating a proposal

Fetch the target and the topic independently of the checkout, check out the topic, and run the check with the landing branch, the full commit IDs, the exact description and the author:

```bash
aisignoff check-pr --base "$BASE_SHA" --landing-branch main --topic "$TOPIC_SHA" \
  --declare-from description.md --author "$AUTHOR"
```

To require the two results separately, write the JSON once and read each status in a job of its own:

```bash
aisignoff check-pr --base "$BASE_SHA" --landing-branch "$BASE_BRANCH" \
  --topic "$TOPIC_SHA" --declare-from description.md --author "$AUTHOR" > proposal.json || :
jq -e '.candidate.status == 0' proposal.json   # the Candidate job
jq -e '.protection.status == 0' proposal.json  # the Protection job
```

A command line that can't be parsed gives exit code `2` and no JSON, so a missing or empty `proposal.json` must fail both jobs; `jq -e` does. [Set up CI](ci.md#pull-requests) has the workflows for GitHub and the values for other hosts.

Run the check again when the target, the topic, the description or the organisation's default gate changes. It catches mistakes. It doesn't prove that a review took place, or that the description is still the one that was checked when the pull request merges.

## Protected inputs

Protection applies when the target or the proposal uses history mode, including the change that adopts it or leaves it. When both use static mode, or neither has `SIGNOFF.toml`, it isn't applicable (`0`), and Candidate still checks the proposal. If a file needed to tell the mode can't be read, the check gives an error rather than assume static mode.

When it applies, it compares the type, mode and content of these paths between the target and the proposal, and for a folder everything in it:

- **In the project root:** `SIGNOFF.toml` as a whole, with its comments, annotations, corrections and a person's attestations; the gate file `.github/aisignoff-gate.toml`; `.git-blame-ignore-revs`; and the `ignore-revs-file` of both sides.
- **In the repository root, by host:** the host's workflow and action folders and its code owners file ([Host paths](#host-paths)).
- **Any path given with `--protect-path`.**

Adding, removing, renaming or changing such a path counts, also next to ordinary changes, and also where the proposal's `exclude` would leave the file out. Whether a path is protected doesn't depend on whether the proposed configuration or gate is valid.

**Not protected:** the record files of the review folder. Candidate checks them: that they are valid and fresh, and that the folder only grows. A protected change may come with code and reviews, but waiving Protection never makes an invalid review count.

**An unreadable `SIGNOFF.toml`.** If the target uses history mode and the proposal changes `SIGNOFF.toml` into a file that can't be read, Protection reports that change with `incomplete: true`, since the other paths the file would select can't be found, and Candidate gives `2`. Waiving the known change doesn't validate the unknown ones. If the target's own `SIGNOFF.toml` can't be read, there is no comparison at all: both are `2`.

**The review folder and the host's folders.** With history mode, Candidate refuses a review folder that overlaps `workflows` or `actions` under `.github`, `.gitlab`, `.forgejo` or `.gitea`, since files in the review folder need no declaration. This list is fixed and doesn't follow `GIT_HOST`, which selects only Protection's paths. In static mode it doesn't: check `[review] dir` yourself there.

## Host paths

The runner sets `GIT_HOST` to the host it runs on. It selects the folder whose paths are protected; without it, `github`. It doesn't move the gate file, which stays `.github/aisignoff-gate.toml`, and doesn't detect the host. An empty or invalid value gives Protection `2`.

| `GIT_HOST` | Protected paths |
|---|---|
| every `NAME` | `.NAME/workflows`, `.NAME/actions`, `.NAME/CODEOWNERS` |
| `github` | also `CODEOWNERS`, `docs/CODEOWNERS` |
| `forgejo`, `gitea` | also `.github/workflows`, `.github/actions`, which these hosts use where their own folder is missing |

Add with `--protect-path PATH` every other path that the host runs or reads for the checks: repository-relative, literal, without a glob. For GitLab, `GIT_HOST=gitlab` doesn't cover the root-level `.gitlab-ci.yml`:

```bash
GIT_HOST=gitlab aisignoff check-pr --base "$BASE_SHA" --landing-branch "$BASE_BRANCH" \
  --topic "$TOPIC_SHA" --declare-from description.md --author "$AUTHOR" \
  --protect-path .gitlab-ci.yml > proposal.json || :
```

Add the files that `.gitlab-ci.yml` includes as well, and any workflow folders a host administrator configured. Set `GIT_HOST` and `--protect-path` in the CI configuration that the proposal can't change, never from the proposal's own files.

## Requiring and overriding results

aisignoff doesn't configure the host. Its required checks, their bypass and the workflow that runs them are set up there:

1. **Require Candidate.** It is the check of the declarations.
2. **Require Protection, or leave it advisory.** Required, a change of the policy needs a maintainer to land it. Advisory, anyone who can merge can change the policy in a pull request, and the lower requirements apply to that same pull request.
3. **Give maintainers a bypass of Protection alone.** Where the host supports it, put the two checks into separate rulesets and give maintainers a bypass of the Protection ruleset for pull requests. A bypass applies to a whole ruleset, not to one reason it fails, so keep Candidate and unrelated checks in other rulesets.
4. **Protect the workflow.** The workflow that runs the check is itself a protected path; restrict who may change it on the host as well.

There is no option of aisignoff that overrides Protection: a flag the proposal could set would authorise nothing.

**A broken target.** If the target's `SIGNOFF.toml` is malformed, Candidate can't prove that the evidence already recorded survives, and a bypass of Protection doesn't help. Repair it under the old pin with a release that can read it, following [Upgrading](migrating.md). Where that isn't possible, a maintainer inspects the exact replacement and any evidence it loses before it lands, outside the check: nothing in the proposal can authorise that.

## Merge queues

A merge queue's check of the commit that lands is not the check of the pull request: a green queue run doesn't show that Protection was evaluated. `check-pr` refuses a queue's run. Keep the pull request's checks required, and check the queue's behaviour on your host before relying on it ([Merge queues](pull-requests.md#merge-queues)).
