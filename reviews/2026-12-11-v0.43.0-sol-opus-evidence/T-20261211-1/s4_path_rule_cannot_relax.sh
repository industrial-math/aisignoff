#!/bin/bash
# A rule for a path can only add to the "**" rule: the description as a whole is judged with "**" (gate.md "The
# rules"). A docs-only change, with docs/** relaxing min-human / min-tier / min-ai of **.
. /tmp/v043-review/T-20261211-1/lib.sh
R=/tmp/v043-review/T-20261211-1/r4; newrepo $R
signoff
gatefile <<'T'
version = 1
inherit = false
[[model]]
name = "Claude Haiku"
vendor = "Anthropic"
tier = 1
[[model]]
name = "Claude Opus"
vendor = "Anthropic"
tier = 3
[[develop]]
path = "**"
min-tier = 2
[[develop]]
path = "docs/**"
min-tier = 0
[[review]]
path = "**"
min-human = "H1"
[[review]]
path = "docs/**"
min-human = "H0"
T
mkdir docs; printf 'x\n' > docs/d.md; printf 'a\n' > f.py
commit init
git switch -q -c pr; printf 'x\ny\n' > docs/d.md; commit_plain docs
printf 'AI-Generation: G3\nAssisted-by: Claude Haiku 4 (Anthropic)\nHuman-Review: H0\nReviewed-by: Jane\n' > /tmp/v043-review/T-20261211-1/d4.md
echo "== docs-only change by a tier-1 model, H0 (docs/** asks min-tier 0 and H0)"
$A lint --declare-from /tmp/v043-review/T-20261211-1/d4.md --base main; echo "lint exit: $?"
