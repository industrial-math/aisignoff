#!/bin/bash
# The check reads the record files as HEAD has them (contract 4.4.3). An uncommitted record file that isn't valid,
# and a committed record that the work tree deletes.
. /tmp/v043-review/T-20261211-1/lib.sh
R=/tmp/v043-review/T-20261211-1/r5; newrepo $R
signoff; printf 'a\n' > f.py; commit init
git switch -q -c pr; printf 'a\nb\n' > f.py; commit_plain change
mkdir -p reviews; echo r > reviews/pr.md; selfrec f.py reviews/pr.toml A2 none reviews/pr.md; commit_plain review
echo "== committed record, plus an untracked record file that isn't valid TOML"
printf '[[attestations]\n' > reviews/scratch.toml
$A lint --declare-from $(desc) --base main 2>&1 | head -3; echo "lint exit: ${PIPESTATUS[0]}"
rm reviews/scratch.toml
echo "== the committed record deleted in the work tree (not committed)"
rm reviews/pr.toml
$A lint --declare-from $(desc) --base main 2>&1 | head -3; echo "lint exit: ${PIPESTATUS[0]}"
lines --declare-from $(desc) --base main | grep '^f.py'
