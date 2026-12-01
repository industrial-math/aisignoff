# aisignoff

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24020702.svg)](https://doi.org/10.5281/zenodo.24020702)
[![PyPI](https://img.shields.io/pypi/v/aisignoff.svg)](https://pypi.org/project/aisignoff/)
[![Docs](https://img.shields.io/badge/docs-online-9558B2.svg)](https://www.industrial-mathematics.org/aisignoff/)

[![AI generation](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-generation.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
[![Human review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-human-review.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
[![AI review](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-ai-review.json)](https://www.industrial-mathematics.org/aisignoff/signoff/)
![AI review findings](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/industrial-math/aisignoff/badges/aisignoff-findings.json)

**aisignoff records how each file, and each line, of a repository was made and checked:** how much an AI generated (G0–G3), how thoroughly a human reviewed it (H0–H3), and how thoroughly an AI reviewed it (A0–A3). `aisignoff lint` checks those declarations in CI.

It works like [REUSE](https://reuse.software) does for licences: a path-based `SIGNOFF.toml`, declarations in commit messages and pull request descriptions, and a `lint` command. With `[history]`, each pull request declares exactly the lines it changes, with its description. The name is meant both ways: the AI signs off, and so does the human ("ai", said in German, sounds like "I"). It's a declaration, not a cryptographic signature.

## Install

```bash
pipx install aisignoff        # or: uv tool install aisignoff, or: pip install aisignoff
```

Requires Linux, Python 3.11 or newer and git 2.34 or newer; no other dependencies.

## Quick start

```bash
# a default for everything: written by a human, reviewed line by line, no AI review
aisignoff init -g G0 -H H2 -a A0 --reviewed-by "Jane Doe"

# what is different, by file, folder or glob (the last matching annotation wins)
aisignoff annotate results/ -g G2 -H H1 -a A1 \
    --assisted-by "Claude Opus 5.5 (Anthropic)" \
    --ai-reviewed-by "Claude Opus 5.5 (Anthropic), new session without the generating conversation" \
    --reviewed-by "Jane Doe"

# every file declared correctly?
aisignoff lint
```

Then add [`signoff-lint.yml`](https://github.com/industrial-math/aisignoff/blob/main/examples/workflows/signoff-lint.yml) to `.github/workflows/` and require its check on the default branch. To let pull requests declare their own lines, add `[history]` to `SIGNOFF.toml`: see the [quick start](https://www.industrial-mathematics.org/aisignoff/getting-started/).

## Documentation

**[www.industrial-mathematics.org/aisignoff](https://www.industrial-mathematics.org/aisignoff/)**:

- [Levels and rules](https://www.industrial-mathematics.org/aisignoff/levels/): what G, H and A mean and what each requires
- [Declaring files](https://www.industrial-mathematics.org/aisignoff/files/): `SIGNOFF.toml` annotations
- [Declaring lines](https://www.industrial-mathematics.org/aisignoff/history/): one owner per line, pull request descriptions, `[[commits]]` and attestations
- [The blame cache](https://www.industrial-mathematics.org/aisignoff/cache/): what keeps the line-by-line check fast on long histories
- [CI and workflows](https://www.industrial-mathematics.org/aisignoff/ci/): example workflows, merge methods, merge queues, pre-commit
- [Reports](https://www.industrial-mathematics.org/aisignoff/report/): the folder report ([aisignoff's own](https://www.industrial-mathematics.org/aisignoff/signoff/)), `aisignoff diff` and badges
- [The gate](https://www.industrial-mathematics.org/aisignoff/gate/): the rules a pull request has to meet (the ranking of models by tier, version and effort, and the rules by path), which never apply to what has landed
- [Known limitations](https://www.industrial-mathematics.org/aisignoff/limitations/): what the line model can't express, and where aisignoff is best effort
- [Command reference](https://www.industrial-mathematics.org/aisignoff/commands/), [`SIGNOFF.toml` reference](https://www.industrial-mathematics.org/aisignoff/signoff-toml/), [changelog](https://www.industrial-mathematics.org/aisignoff/changelog/)

## License

[MIT](LICENSE)
