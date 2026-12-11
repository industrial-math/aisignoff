#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > a
commit initial
"$A" attest a -a A1 --findings major --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to reviews/red.toml
commit reviewed
git switch -qc pr
git mv a b
commit 'red to b'
echo blue > a
commit 'new a' "$X"
echo branch
parts --declare-from - --base main <<<"$X"
git switch -q --detach main
git merge -q --no-ff pr -m merge -m "$X"
echo preview
parts --declare-from - --base HEAD^1 <<<"$X"
echo landed
parts --landed
git blame --first-parent b
