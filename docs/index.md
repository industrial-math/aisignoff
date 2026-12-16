# aisignoff

**aisignoff records how each line of a repository was made and checked:** how much an AI generated, how thoroughly a human reviewed it, and how thoroughly an AI reviewed it. `aisignoff lint` checks those declarations in CI, the way a test suite checks code, and reports show them like a coverage report.

```bash
pipx install aisignoff
aisignoff init -g G0 -H H2 --reviewed-by "Jane Doe" --history
aisignoff lint
```

## What it is for

Research code, analysis scripts, papers and data are increasingly written with AI help. Readers, reviewers and co-authors need to know which parts were, and what was done to check them. aisignoff makes that a property of the repository, kept next to the code and checked on every change. It works like [REUSE](https://reuse.software) does for licences. The name is meant both ways: the AI signs off, and so does the human ("ai", said in German, sounds like "I").

## The levels

Every line gets one level on each of three axes:

| | Generation | Human review | AI review |
|---|---|---|---|
| **0** | **G0** Human | **H0** Plausibility check | **A0** No independent AI review |
| **1** | **G1** AI-assisted | **H1** Tested | **A1** Context-free check (a new session) |
| **2** | **G2** AI-generated | **H2** Reviewed line by line | **A2** Check by a different model |
| **3** | **G3** AI-autonomous | **H3** Independently validated | **A3** Validated by a different model |

Reports add **Findings**: the most severe problem the independent AI reviews of a line left open, from **F0** (nothing) to **F3** (critical), or **F-** where no review has covered the line since it last changed. What each level requires is on [Levels and findings](levels.md).

## How it works

1. **Each pull request declares its lines.** Its description says the levels of the change. It lands in git as the message of the merge or squash commit, and that commit owns the lines it landed: a line's levels are those of the commit that last changed it on the default branch ([How a line gets its levels](history.md)).
2. **The check before the merge** reads the description before it lands: complete, consistent with the change's commits, and within the repository's [gate](gate.md), which sets which models may write a path and which reviews it needs ([The check before the merge](pull-requests.md)).
3. **Reviews are recorded on their own.** A person's later review goes into `SIGNOFF.toml`. An independent AI review goes into a review-folder record: a `self` record can review the change before it lands, while a commit or content record reviews it later. Reviews raise levels, and the deepest review anchors the findings ([Reviews](reviews.md)).
4. **Reports** show the result: a summary, a folder report, the lines of a pull request, and README [badges](report.md#badges).

`SIGNOFF.toml` holds the settings, a fallback declaration for lines no commit declares, and a person's corrections and reviews. A repository that doesn't work through pull requests can declare whole files there instead, without history: [static mode](files.md), whose results are marked self-declared.

## Where to go next

- [Quick start](getting-started.md): from nothing to a checked repository.
- [How a line gets its levels](history.md), [Reviews](reviews.md): the model.
- [The check before the merge](pull-requests.md) and [the gate](gate.md): what a pull request must declare.
- [CI and workflows](ci.md): the workflows to copy.
- Reference: [commands](commands.md), [`SIGNOFF.toml`](signoff-toml.md), [the 1.0 contract](contract.md), [changelog](changelog.md).
