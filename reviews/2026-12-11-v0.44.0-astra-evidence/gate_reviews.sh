#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo original > f
cat > "$G" <<'END'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
min-human = "H2"
min-ai = "A1"
END
commit setup
"$A" attest f -a A1 --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --findings major --to reviews/r.toml
"$A" attest f -H H2 --reviewed-by Pat
commit reviewed
echo replacement > f
commit replacement
git switch -qc restore
echo fresh > f
commit fresh
echo 'different content'
check main "$X"
echo original > f
commit restore
echo 'restored content'
check main "$X"
parts --declare-from - --base main <<<"$X"
git switch -q --detach main
git merge -q --no-ff restore -m preview
check HEAD^1 "$X"
for how in merge squash; do
 git switch -q --detach main
 if [[ "$how" = merge ]]; then git merge -q --no-ff restore -m land -m "$X"; else git merge -q --squash restore; commit land "$X"; fi
 echo "$how"
 parts --landed
done
