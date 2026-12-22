# AIsignoff

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24020702.svg)](https://doi.org/10.5281/zenodo.24020702)
[![PyPI](https://img.shields.io/pypi/v/aisignoff.svg)](https://pypi.org/project/aisignoff/)
[![Docs](https://img.shields.io/badge/docs-online-9558B2.svg)](https://www.industrial-mathematics.org/aisignoff/)

[![AI generation](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-generation.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
[![Human review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-human-review.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
[![AI review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-ai-review.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
![AI review findings](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-findings.json)

**AIsignoff records how each line of a repository was made and checked:** how much an AI generated it (G0–G3), how thoroughly a person reviewed it (H0–H3), and how thoroughly an independent AI reviewed it (A0–A3).

- Each pull request declares the generation and the human review of its change in its description. The merge or squash commit carries it into git, and owns the lines it landed.
- An independent AI reviewer records its review in the review folder, with its findings and report.
- `aisignoff check-pr` checks a pull request before the merge, against the repository's gate: which models may write a path, which reviews it needs. `aisignoff lint` checks every line of the repository.
- Reports and badges show the result.

A level is a declaration, not a cryptographic signature: AIsignoff checks that the declarations are complete and follow the rules, not who did the work.

The tool is written AIsignoff; its command, its package on PyPI and its files are `aisignoff`.

## Install

```bash
pipx install aisignoff        # or: uv tool install aisignoff, or: pip install aisignoff
```

Requires Linux, Python 3.11 or newer and git 2.34 or newer; no other dependencies.

## Quick start

```bash
# SIGNOFF.toml with [history], the gate file, and a pointer for AI agents in AGENTS.md.
# The annotation declares the lines that no commit declares, such as the history before aisignoff.
aisignoff init -g G0 -H H1 --reviewed-by "Jane Doe" --history

aisignoff lint      # is every line declared correctly?
```

Then add the CI workflow and set GitHub's merge commit message to the pull request's title and description: see the [quick start](https://www.industrial-mathematics.org/aisignoff/getting-started/).

## Documentation

**[www.industrial-mathematics.org/aisignoff](https://www.industrial-mathematics.org/aisignoff/)**:

- [Levels and findings](https://www.industrial-mathematics.org/aisignoff/levels/): what G, H, A and F mean
- [How a line gets its levels](https://www.industrial-mathematics.org/aisignoff/history/) and [Reviews](https://www.industrial-mathematics.org/aisignoff/reviews/): the model
- [Declare a pull request](https://www.industrial-mathematics.org/aisignoff/pull-requests/), [Record a review](https://www.industrial-mathematics.org/aisignoff/record-a-review/), [Set up the gate](https://www.industrial-mathematics.org/aisignoff/gate/), [Set up CI](https://www.industrial-mathematics.org/aisignoff/ci/): the tasks
- [Commands](https://www.industrial-mathematics.org/aisignoff/commands/), [`SIGNOFF.toml`](https://www.industrial-mathematics.org/aisignoff/signoff-toml/), [the 1.0 contract](https://www.industrial-mathematics.org/aisignoff/contract/), [changelog](https://www.industrial-mathematics.org/aisignoff/changelog/): the reference
- [AIsignoff's own report](https://www.industrial-mathematics.org/aisignoff/signoff/)

## License

[MIT](LICENSE)
