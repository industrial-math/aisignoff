# aisignoff

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24020702.svg)](https://doi.org/10.5281/zenodo.24020702)
[![PyPI](https://img.shields.io/pypi/v/aisignoff.svg)](https://pypi.org/project/aisignoff/)
[![Docs](https://img.shields.io/badge/docs-online-9558B2.svg)](https://www.industrial-mathematics.org/aisignoff/)

[![AI generation](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-generation.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
[![Human review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-human-review.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
[![AI review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-ai-review.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
![AI review findings](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-findings.json)

**aisignoff records how each line of a repository was made and checked:** how much an AI generated (G0–G3), how thoroughly a human reviewed it (H0–H3), and how thoroughly an AI reviewed it (A0–A3). Each pull request declares the generation and human review of the lines it changes, in its description, and its AI reviewer records the review in the review folder; `aisignoff lint` checks the declarations in CI, before and after the merge.

It works like [REUSE](https://reuse.software) does for licences, with git's history in place of file headers: the commit that last changed a line declares it, independent AI reviews are recorded in a review folder, and a gate decides which models may write a path and which reviews it needs. The name is meant both ways: the AI signs off, and so does the human ("ai", said in German, sounds like "I"). It's a declaration, not a cryptographic signature.

## Install

```bash
pipx install aisignoff        # or: uv tool install aisignoff, or: pip install aisignoff
```

Requires Linux, Python 3.11 or newer and git 2.34 or newer; no other dependencies.

## Quick start

```bash
# SIGNOFF.toml with [history], the gate file, and a section in AGENTS.md;
# the annotation declares the lines no commit declares (the history before)
aisignoff init -g G0 -H H1 --reviewed-by "Jane Doe" --history

aisignoff lint                                     # every line declared correctly?
aisignoff lint --declare-from description.md       # working estimate for a pull request
```

Then add [`signoff-lint.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-lint.yml) to `.github/workflows/`, require its check on the default branch, and set GitHub's merge commit message to the pull request's title and description: see the [quick start](https://www.industrial-mathematics.org/aisignoff/getting-started/).

## Documentation

**[www.industrial-mathematics.org/aisignoff](https://www.industrial-mathematics.org/aisignoff/)**:

- [Levels and findings](https://www.industrial-mathematics.org/aisignoff/levels/): what G, H, A and F mean and what each requires
- [How a line gets its levels](https://www.industrial-mathematics.org/aisignoff/history/): one owner per line, pull request descriptions, corrections
- [Reviews](https://www.industrial-mathematics.org/aisignoff/reviews/): a person's reviews, the review folder, how reviews combine, starting fresh
- [The check before the merge](https://www.industrial-mathematics.org/aisignoff/pull-requests/) and [the gate](https://www.industrial-mathematics.org/aisignoff/gate/): what a pull request must declare, the ranking of models and the rules by path
- [Annotations and static mode](https://www.industrial-mathematics.org/aisignoff/files/): `SIGNOFF.toml` annotations, and declaring whole files without history
- [CI and workflows](https://www.industrial-mathematics.org/aisignoff/ci/) and [the blame cache](https://www.industrial-mathematics.org/aisignoff/cache/)
- [Reports and badges](https://www.industrial-mathematics.org/aisignoff/report/): the folder report ([aisignoff's own](https://www.industrial-mathematics.org/aisignoff/signoff/)), `aisignoff diff` and badges
- [Command reference](https://www.industrial-mathematics.org/aisignoff/commands/), [`SIGNOFF.toml` reference](https://www.industrial-mathematics.org/aisignoff/signoff-toml/), [the 1.0 contract](https://www.industrial-mathematics.org/aisignoff/contract/), [known limitations](https://www.industrial-mathematics.org/aisignoff/limitations/), [changelog](https://www.industrial-mathematics.org/aisignoff/changelog/), [upgrading](https://www.industrial-mathematics.org/aisignoff/migrating/)

## License

[MIT](LICENSE)
