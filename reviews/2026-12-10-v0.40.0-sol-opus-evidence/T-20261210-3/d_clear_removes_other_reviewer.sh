#!/bin/bash
# Two reviewers with path-limited records (the one way two reviews of one change can coexist). The first
# reviewer's further round follows the guide: 'attest --clear' removes the second reviewer's record too.
. /tmp/v040-review/T-20261210-3/lib.sh
mkrepo /tmp/v040-review/T-20261210-3/repo-d >/dev/null
git switch -qc pr
printf 'a\nb\nc\nd\n' > f.py; printf 'x\ny\n' > g.py; git commit -qam "change"
mkdir -p reviews; echo r1 > reviews/r1.md; echo r2 > reviews/r2.md
$AIS attest --self f.py -a A2 --findings minor --ai-reviewed-by "GPT Sol 6 (OpenAI) [effort=high], reviews/r1.md" --to reviews/r1.toml >/dev/null
git add reviews/r1.*; git commit -qm "reviewer 1: f.py"
$AIS attest --self g.py -a A2 --findings none --ai-reviewed-by "Claude Fable 5 (Anthropic) [effort=high], reviews/r2.md" --to reviews/r2.toml >/dev/null
git add reviews/r2.*; git commit -qm "reviewer 2: g.py"
preview | tail -1
printf 'a\nb\nc\nd fixed\n' > f.py; git commit -qam "fix reviewer 1's finding in f.py"
echo "== reviewer 1, further round of f.py as the review guide says:"
$AIS attest --clear | sed 's/^/    /'
ls reviews | sed 's/^/    left: /'
