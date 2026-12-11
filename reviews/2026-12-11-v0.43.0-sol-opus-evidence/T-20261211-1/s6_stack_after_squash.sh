#!/bin/bash
# Stacked pull requests, the lower one squash-merged first (ordinary GitHub use). B was cut from A's branch; after A
# lands as a squash commit, B's reviewer records B's review with attest --self, then the check runs (locally and as
# CI's merge preview).
. /tmp/v043-review/T-20261211-1/lib.sh
R=/tmp/v043-review/T-20261211-1/r6; newrepo $R
signoff; printf 'a\n' > f.py; printf 'x\n' > g.py; commit init
git switch -q -c A; printf 'a\nb\n' > f.py; commit_plain 'A: f.py'
mkdir -p reviews; echo r > reviews/a.md; selfrec f.py reviews/a.toml A2 major reviews/a.md; commit_plain 'review of A'
git switch -q -c B; printf 'Z\na\nb\n' > f.py; printf 'x\ny\n' > g.py; commit_plain 'B: continues f.py (a line on top), g.py'
git switch -q main; git merge -q --squash A; git commit -q -m "A (#1)" -m "$DECL"
echo "== landed on main: A's record reviews/a.toml"; git ls-tree --name-only main reviews/
git switch -q B
echo r > reviews/b.md; git add reviews/b.md; git commit -q -m 'report of B'
echo "== B's reviewer: attest --self"
$A attest --self -a A2 --findings none --to reviews/b.toml --ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/b.md" 2>&1
git status --short
git add -A; git commit -q -m 'review of B'
echo "== local check of B (--base main)"
$A lint --declare-from $(desc) --base main 2>&1 | head -4; echo "lint exit: ${PIPESTATUS[0]}"
echo "== CI: merge preview of main and B (--base HEAD^1)"
git switch -q --detach main; git merge -q --no-ff -m preview B 2>&1 | head -3
$A lint --declare-from $(desc) --base HEAD^1 2>&1 | head -4; echo "lint exit: ${PIPESTATUS[0]}"
echo "== landed anyway (the merge preview's tree, as a merge commit): plain lint and f.py on main"
git switch -q main; git merge -q --no-ff -m "B (#2)" -m "$DECL" B
$A lint >/dev/null 2>&1; echo "lint exit: $?"; git ls-tree --name-only main reviews/; lines | grep '^f.py'
