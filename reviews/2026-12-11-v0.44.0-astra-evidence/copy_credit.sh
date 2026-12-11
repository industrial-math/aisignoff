#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > a
commit initial
first=$(git rev-parse HEAD)
"$A" attest a -a A1 --findings none --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to reviews/red.toml
commit reviewed
git mv a b
commit 'red to b'
echo before
parts
git switch -qc copy
echo unreviewed >> b
git show "$first:a" > a
commit 'reuse old filename'
git switch -q --detach main
git merge -q --no-ff copy -m preview
echo 'merge preview'
check HEAD^1
parts --declare-from - --base HEAD^1 <<<"$D"
for how in merge squash; do
 git switch -q --detach main
 if [[ "$how" = merge ]]; then git merge -q --no-ff copy -m land -m "$D"; else git merge -q --squash copy; commit land; fi
 echo "$how"
 parts --landed
 AISIGNOFF_NO_CACHE=1 parts --landed
done
