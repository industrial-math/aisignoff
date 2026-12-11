#!/bin/bash
# (a) uncommitted edits to a reviewed file: what the local check shows and passes
# (b) the CI merge-preview shape (checkout of main + merge --no-ff, --base HEAD^1) against the landed result
. /tmp/v043-review/T-20261211-1/lib.sh
R=/tmp/v043-review/T-20261211-1/r2; newrepo $R
signoff; printf 'a\nb\nc\nd\n' > f.py; commit init
git switch -q -c pr; printf 'a\nb\nc\nD\n' > f.py; commit_plain change
mkdir -p reviews; echo r > reviews/pr.md; selfrec f.py reviews/pr.toml A2 none reviews/pr.md; commit_plain review
echo "== (a) uncommitted line added to the reviewed f.py after the review"
printf 'a\nb\nc\nD\nUNREVIEWED\n' > f.py
$A lint --declare-from $(desc) --base main; echo "lint exit: $?"
lines --declare-from $(desc) --base main | grep '^f.py'
git checkout -q -- f.py
echo "== (b) main moves (another line of f.py), CI preview = merge of main and pr, --base HEAD^1"
git switch -q main; printf 'A\nb\nc\nd\n' > f.py; commit 'main moves'
git switch -q --detach main; git merge -q --no-ff -m preview pr
$A lint --declare-from $(desc) --base HEAD^1; echo "lint exit: $?"
lines --declare-from $(desc) --base HEAD^1 | grep '^f.py'
echo "-- the same preview checked with --base main (branch name; main hasn't moved since the preview)"
$A lint --declare-from $(desc) --base main >/dev/null; echo "lint exit: $?"
echo "-- landed as a squash"
git switch -q main; git merge -q --squash pr; git commit -q -m "Change (#2)" -m "$DECL"
lines | grep '^f.py'
