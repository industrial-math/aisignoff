#!/bin/bash
# min-ai at the gate: (a) a partial self record, (b) a path rule that relaxes min-ai, (c) a change that only deletes lines
. /tmp/v043-review/T-20261211-1/lib.sh
R=/tmp/v043-review/T-20261211-1/r1; newrepo $R
signoff
gatefile <<'T'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
min-ai = "A1"
[[review]]
path = "docs/**"
min-ai = "A0"
T
printf 'a\nb\n' > f.py; printf 'p\nq\n' > g.py; mkdir docs; printf 'x\n' > docs/d.md
commit init
echo "== (a) change f.py and g.py, self record only for f.py"
git switch -q -c a; printf 'a\nb\nc\n' > f.py; printf 'p\nq\nr\n' > g.py; commit_plain change
mkdir -p reviews; echo r > reviews/a.md; selfrec f.py reviews/a.toml A1 none reviews/a.md; commit_plain review
$A lint --declare-from $(desc) --base main; echo "lint exit: $?"
lines --declare-from $(desc) --base main | grep -v '^SIGNOFF\|^\.github\|^reviews\|docs'
git switch -q main
echo "== (b) change only docs/d.md (docs/** min-ai A0, ** min-ai A1), no review"
git switch -q -c b; printf 'x\ny\n' > docs/d.md; commit_plain docs
$A lint --declare-from $(desc) --base main; echo "lint exit: $?"
git switch -q main
echo "== (c) change only deletes a line of f.py (a check, say), no review"
git switch -q -c c; printf 'a\n' > f.py; commit_plain 'remove line b'
$A lint --declare-from $(desc) --base main; echo "lint exit: $?"
echo "== (d) the same deletion, plus a whitespace-only re-indent of g.py (ignore-whitespace default on)"
printf '    p\n    q\n' > g.py; commit_plain 'reindent'
$A lint --declare-from $(desc) --base main; echo "lint exit: $?"
