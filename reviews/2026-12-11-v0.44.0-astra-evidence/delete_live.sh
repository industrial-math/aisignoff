#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > a
commit initial
"$A" attest a -a A1 --findings major --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to reviews/red.toml
commit reviewed
git mv a b
commit 'red to b'
cp b a
commit 'copy b into a'
echo blue > a
commit 'rewrite copy'
echo 'on main'
parts
"$A" gc --dry-run
git switch -qc drop
git rm -q reviews/red.toml
commit 'drop record'
check main ""
git switch -q --detach main
git merge -q --no-ff drop -m preview
check HEAD^1 ""
echo 'landed'
parts --landed
