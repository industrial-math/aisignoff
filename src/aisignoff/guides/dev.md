# aisignoff guide for the developing agent (aisignoff {{version}})

Use the CI-pinned release and check the applicable gate before writing. The guide reports the
target's gate; the separate candidate check uses the proposal's gate. Legacy binding lint uses
the target's gate. Declare how the work was made. Leave human signoff to the person and AI review
to an independent reviewer.

## What you declare

Choose the highest generation level of any substantial part of the change.

- **G1** The person wrote the change and AI suggested or edited parts.
- **G2** AI wrote substantial parts and the person directed and edited the work.
- **G3** The agent produced the change largely end to end.

Name every contributing model with its actual version, vendor and known effort. Use the model
names from the effective ranking when one applies. Leave `Human-Review` and `Reviewed-by` to the
person signing off. Your own tests and self-checks are part of generation. Leave AI review fields,
findings and A boxes out of descriptions and commit messages. Only independent reviewers record
AI reviews. Leave their records and reports to them.

{{protected_settings}}

When adopting history, make sure the proposed gate file and any inherited organisation default are
usable. A folder move uses a separate empty destination and keeps every file's relative path, type,
mode and bytes in the same commit as the setting change. Moved records retain their original dates;
they do not become fresh reviews of the proposal.
`attest --self` currently refuses a proposal that adopts history or moves the folder. If a candidate
gate requires A1 for a file the same proposal changes, an author cannot use that writer to supply the
needed fresh review on that proposal. Where policy permits, first adopt with a usable A0 minimum and
an empty folder, then propose the stricter gate with an independent fresh review. An inherited strict
minimum can prevent this sequence; arrange the repository's authorized setup before attempting it.

## Where the declaration goes

| Repository | Where to declare |
|---|---|
| `[history]` on, merge or squash pull requests | In the pull request description. The landing commit carries it into history. If a branch commit declares generation, the description must cover at least that level. |
| `[history]` on, direct default-branch commits | In each commit message, as key lines. |
| Static mode (no `[history]`) | In `SIGNOFF.toml`, by the person. Give them the annotation command with the actual generation and model, and leave the human review details for them to fill in. |

For a key-line declaration, put unindented lines outside comments and code blocks. Repeat
`Assisted-by:` for multiple models. The person fills in `Human-Review:` and `Reviewed-by:`.

```text
AI-Generation: G3
Assisted-by: <model name and version> (<vendor>) [effort=<effort>]
Human-Review:
Reviewed-by:
```

For static mode, give the person a command like this. They supply their review level and name.

```bash
aisignoff annotate PATH -g G3 --assisted-by "<model name and version> (<vendor>) [effort=<effort>]" \
    -H H1 --reviewed-by "<human reviewer>"
```

If a landed declaration needs correcting, give the responsible person the commit and the proposed
correction. Leave `[[commits]]` entries to them.

## After an independent review

The author makes any fixes. If a reviewed path or its bytes change, ask the reviewer to review and record it again with
`attest --self`. CI compares the path and blob in the synced candidate. A mode or file-type
change with identical bytes can pass that comparison. A landing file without a `self` entry
contributes A0. A rewrite that preserves the reviewed paths and blobs keeps the reviews. Changed lines in a later pull request
are unreviewed (F-) until covered again. The author leaves findings to the next independent review.

## Prepare the pull request description

Run `aisignoff lint` to check the repository. When the change is ready, use `pr-body` to get the
description to fill in. It prints the repository's template or the owner's default, with a
key-line fallback. Standard output is ready to save for `--body-file`. Standard error explains
where the template came from or why it fell back.

| Command | Use |
|---|---|
| `aisignoff pr-body` | Get the description to fill in. |
| `aisignoff pr-body --model "MODEL" --effort EFFORT` | Prefill your model and effort. Repeat `--model` for several models. |
| `aisignoff pr-body --responsible LOGIN` | Name the human reviewing a bot-opened pull request. |
| `aisignoff pr-body --template NAME` | Select among repository templates. |
| `aisignoff pr-body --remote upstream` | Look up the intended owner's default from a fork. |
| `aisignoff template` | Generate a template from the ranking for maintainers. |

Keep a template's headings and questions, select exactly one G level and all contributing models,
and leave the H boxes unticked. If the template has no declaration fields, keep its headings and
add the key-line declaration. Use one declaration form throughout because CI rejects an axis
declared both ways. Report a template that conflicts with the installed release or effective gate
to the maintainer. Always declare the actual model and effort.

For a bot-opened pull request, put `Responsible person: @LOGIN` on its own line outside comments
and code blocks. Use `--responsible LOGIN` or fill in the placeholder `pr-body` adds when `gh` is
signed in as a bot or GitHub App. For a pull request opened by a person, the author is responsible.

```bash
aisignoff lint
aisignoff pr-body --model "<model name and version>" --effort "<effort>" > description.md
# Fill in the description and have the person complete human signoff before linting it.
aisignoff lint --declare-from description.md --base BASE  # clean checkout of the synced topic
gh pr create --title "TITLE" --body-file description.md
```

Fetch the actual pull request target and use its tip for `BASE`. Only a clean, synchronized proposal can pass the binding check. Only open the pull request when authorised.

If the repository uses the separate candidate and protection checks, inspect both results with
`aisignoff check-pr --base BASE --landing-branch BRANCH --topic TOPIC --declare-from description.md
--author AUTHOR`. `--topic` is required (your branch's tip; add `--preview-topic` with the same commit when a merge
preview is checked out). Candidate uses the proposed gate; legacy `lint --base` uses the target gate and
can disagree. `aisignoff guide --base HEAD` can estimate the committed proposed gate, but is not
the binding proposal check. Follow the repository's trusted CI result for merging.

Full rules: https://www.industrial-mathematics.org/aisignoff/levels/
