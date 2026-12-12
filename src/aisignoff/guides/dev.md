# aisignoff guide for the developing agent (aisignoff {{version}})

You wrote or changed content in a repository that uses aisignoff. Your job is to declare honestly
how the change was made, and to leave the reviews to the reviewers. aisignoff records three levels
per file and per line: AI generation (G0-G3), human review (H0-H3) and AI review (A0-A3).
`aisignoff lint` checks the declarations in CI.

## What you declare

- **Generation: your level.** The highest level of any substantial part of the change:
  - **G1** AI-assisted: a person wrote it, you suggested or edited parts.
  - **G2** AI-generated: you wrote substantial parts, a person steered step by step and edited.
  - **G3** AI-autonomous: you produced it largely end to end from a goal, an issue or a short instruction.
- **Assisted-by: your model,** with its version, vendor and effort, for example `Claude Opus 5.5 (Anthropic) [effort=high]` (the section "The gate" below lists the names the gate expects).
  Name every model that wrote a substantial part.
- **Human review: not yours.** Leave it to the person who reviews: `Human-Review:` empty (or the
  H boxes of the template unticked). Never tick H0-H3 and never write a `Reviewed-by` yourself.
- **AI review: not in the description.** A description declares generation and human review only;
  its AI review is A0. Your own tests, rereading and self-checks are part of generating, not a
  review. An independent reviewer records its review in the review folder, never you.

## What you never write

- **An AI review or its findings.** No `AI-Review`, `AI-Reviewed-by` or `AI-Review-Findings` line
  and no A box: the check before the merge fails a description that gives one. The reviewer adds
  its record and report to the branch itself; never edit, lower or reword them.
- **Review records for yourself:** no `aisignoff attest`, no `[[commits]]` entry and no annotation
  that raises Human-Review. With `[history]`, `SIGNOFF.toml` never holds an AI review, not even A0.
- **`SIGNOFF.toml`: never.** It is the file a person signs off: the rules, a person's reviews and
  the generations only a person can give. Without `[history]`, give the person the `annotate`
  command for your files instead (see below).
- **The gate file** (`.github/aisignoff-gate.toml`): never. Its rules are the default branch's, and
  the check before the merge fails a change that adds, changes or deletes it.
- **The review folder** (`reviews/` unless `[review] dir` says otherwise): never modify or delete a
  file there, and never add a record file to it. It holds the reviewers' records (a reviewer adds
  the record of your change to your branch); the check before the merge fails a change that edits
  one.

## When a landed commit is declared wrong

Don't correct it yourself: a `[[commits]]` entry is a person's word, in `SIGNOFF.toml`. Tell the
person responsible which commit it is and what you think it should say.

## Where the declaration goes

| The repository | Declare in |
|---|---|
| `[history]` on, pull requests merged or squashed | the pull request description: the ticked boxes of its template, or "Key: value" lines. One form per description, never both |
| `[history]` on, commits made on the default branch directly | every commit message, as "Key: value" lines |
| no `[history]` | `SIGNOFF.toml`, by the person: put `aisignoff annotate PATH -g G3 --assisted-by "<model>" -H <their level> --reviewed-by <them>` for the files you added or changed in the pull request description, for them to run |

"Key: value" lines, anywhere in the message body (not in a code block):

```
AI-Generation: G3
Human-Review:
Assisted-by: Claude Opus 5.5 (Anthropic) [effort=high]
```

## Opening the pull request

Start the description from the repository's pull request template: GitHub fills it in only in its
web form, not for `gh pr create --body`, `--body-file` or the API. `aisignoff pr-body` prints the
template GitHub would use: the repository's own, else the default in its owner's `.github`
repository. Fill it in and pass it on, for example:

```bash
aisignoff pr-body --model "Claude Opus 5" > description.md   # your model's box ticked, with your effort
# then fill it in: what changed, and the rest of the declaration
gh pr create --title "..." --body-file description.md
```

Keep the template's headings and questions as they are, tick only the boxes this guide gives you,
and leave the human review boxes unticked. Without any template it prints the "Key: value" lines.

**Opened by a bot account?** When the pull request is opened under a bot or GitHub App account
(a login ending in `[bot]`, such as a workflow's `GITHUB_TOKEN`), the description must name the
human who reviews it, on a line of its own outside comments and code blocks:

```
Responsible person: @<their GitHub login>
```

A bot can't take responsibility, so without that line the check fails. `aisignoff pr-body` adds the
line when gh is signed in as a bot; give the person with `--responsible LOGIN`, or replace the
placeholder it leaves. Under a person's account the author is the responsible human: add no line.

On a pull request's branch, commit messages need no declaration: the commit that lands the pull
request (its merge or squash commit, with the description) declares all its lines. A branch commit
that says a higher `AI-Generation:` than the description fails the check: declare the highest
generation of the whole change in the description.

Take the default branch in (merge or rebase) when the check says so: when your change edits a file
that the default branch renamed or deleted since you started, or changes a protected file (such as
the gate file) that the default branch changed too. Then the edit is where it will land.

## After an independent review

- The reviewer reports and changes nothing; the fixes are yours, in this change or a later one.
- The review names each file it reviewed and its content. A change of a reviewed file after the
  review (a fix, also one folded into an earlier commit, a rebase or a merge from the base branch
  that changes the file) fails the check before the merge, and the file is reviewed again: the
  reviewer runs `aisignoff attest --self` again, which replaces the old entries. A file you add or
  change after the review that no entry names passes, with no AI review (A0) for its lines. Rewriting
  your branch without changing its content (squashing it, a rebase that leaves the reviewed files as
  they are) keeps the review. Lines changed by a later pull request go back to F- (unreviewed) until
  a review covers them. Either way, don't declare the old review for the new lines. You never clear a finding: the
  next review, at least as deep as the deepest review of those lines, records your fix.
- A review with findings is still mergeable. A finding is recorded and shown, never a threshold.

## Check before you push

```bash
aisignoff lint                                                   # the repository as it is
aisignoff lint --declare-from description.md --base origin/main  # with [history]: the pull request
```

`lint` fails on the empty human review until the person fills it in. That is the human signoff, not your error.

Full rules: https://www.industrial-mathematics.org/aisignoff/levels/
