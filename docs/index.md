# AIsignoff

**AIsignoff records how each line of a repository was made and checked:** how much an AI generated it, how thoroughly a person reviewed it, and how thoroughly an independent AI reviewed it. The record lives in git's history, next to the code. `aisignoff lint` checks it in CI, as a test suite checks code, and reports show it as a coverage report shows tests.

The tool is written AIsignoff; its command, its package on PyPI and its files are `aisignoff`.

```bash
pipx install aisignoff
aisignoff init -g G0 -H H1 --reviewed-by "Jane Doe" --history
aisignoff lint
```

## What it is for

Code, analysis scripts, papers and data are more and more written with AI help. Readers, reviewers and co-authors need to know which parts were, and what was done to check them. AIsignoff makes that a property of the repository: declared with each change, checked before the merge, and kept with the code.

A level is a declaration, not a proof. AIsignoff checks that every line is declared and that the declarations follow the rules. It can't verify who reviewed, or how; that rests with the people who declare it and the repository's own controls.

The name is meant both ways: the AI signs off, and so does the human ("ai", said in German, sounds like "I"). It is no cryptographic signature.

## The levels

Every line has one level on each of three axes:

| | Generation | Human review | AI review |
|---|---|---|---|
| **0** | **G0** Human | **H0** Plausibility check | **A0** No independent AI review |
| **1** | **G1** AI-assisted | **H1** Tested | **A1** Context-free check (a new session) |
| **2** | **G2** AI-generated | **H2** Reviewed line by line | **A2** Check by a different model |
| **3** | **G3** AI-autonomous | **H3** Independently validated | **A3** Validated by a different model |

Reports add the **findings** of a line: the most severe problem its AI reviews left open, from **F0** (nothing) to **F3** (critical), or **F-** where no review with findings covers it. [Levels and findings](levels.md) defines each level and what it requires.

## How it works

1. **A pull request declares its change.** Its description gives the generation and the human review. It lands as the message of the merge or squash commit, and that commit owns the lines it landed: a line's levels are those of the commit that last changed it on the default branch ([How a line gets its levels](history.md)).
2. **An independent AI reviewer records its review.** It adds a record file to the review folder, on the pull request's branch before the merge, or in a pull request of its own later. Reviews only raise levels, and they set the findings ([Reviews](reviews.md)).
3. **The check before the merge judges the pull request.** `aisignoff check-pr` reads the description and the records: complete, consistent with the branch's commits, and within the repository's [gate](gate.md), which says which models may write a path and which reviews it needs ([Declare a pull request](pull-requests.md)).
4. **Reports show the result:** a summary, an interactive folder report, the lines of a pull request, and badges for a README ([Reports and badges](report.md)).

`SIGNOFF.toml` holds the settings, the declaration of lines that no commit declares (such as the history before AIsignoff), and a person's corrections and reviews. A repository that doesn't work through pull requests can declare whole files there instead, without history: [static mode](files.md), whose results are marked *static*.

## Where to go next

- [Quick start](getting-started.md): from nothing to a checked repository on GitHub.
- Concepts: [Levels and findings](levels.md), [How a line gets its levels](history.md), [Reviews](reviews.md), [Annotations and static mode](files.md), and the [Glossary](glossary.md).
- Tasks: [Declare a pull request](pull-requests.md), [Record a review](record-a-review.md), [Work with AI agents](agents.md), [Set up CI](ci.md), [Fix mistakes](fixing.md).
- Reference: [commands](commands.md), [`SIGNOFF.toml`](signoff-toml.md), [known limitations](limitations.md), [the 1.0 contract](contract.md).
