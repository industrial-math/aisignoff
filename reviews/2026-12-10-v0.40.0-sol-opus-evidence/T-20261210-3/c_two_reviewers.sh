#!/bin/bash
# Two independent reviews of one change (an A1 and an A2 by different models, or two A2 by two vendors):
# the docs say "a second reviewer's record" may follow the review; for a review of the whole change it can't.
. /tmp/v040-review/T-20261210-3/lib.sh
mkrepo /tmp/v040-review/T-20261210-3/repo-c >/dev/null
git switch -qc pr
printf 'a\nb\nc\nd\n' > f.py; printf 'x\ny\n' > g.py; git commit -qam "change"
mkdir -p reviews; echo r1 > reviews/r1.md; echo r2 > reviews/r2.md
$AIS attest --self -a A2 --findings minor --ai-reviewed-by "GPT Sol 6 (OpenAI) [effort=high], reviews/r1.md" --to reviews/r1.toml >/dev/null
git add reviews; git commit -qm "first reviewer"
echo "== second reviewer runs attest --self for the whole change:"
$AIS attest --self -a A2 --findings none --ai-reviewed-by "Claude Fable 5 (Anthropic) [effort=high], reviews/r2.md" --to reviews/r2.toml 2>&1 | sed 's/^/    /'
echo "    exit=${PIPESTATUS[0]}"
echo "== second reviewer writes the record by hand and commits it after the first:"
record reviews/r2.toml A2 none "Claude Fable 5 (Anthropic) [effort=high], reviews/r2.md"
git add reviews; git commit -qm "second reviewer"
preview
