#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > a
echo blue > b
cat > "$G" <<'END'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
min-ai = "A1"
END
commit initial
git switch -qc pr
echo cyan > a
echo orange > b
commit add
"$A" attest --self a -a A1 --findings none --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to reviews/a.toml
commit first
check
"$A" attest --self b -a A1 --findings none --ai-reviewed-by "Claude Opus 6 (Anthropic), new session" --to reviews/b.toml
commit second
check
git switch -q --detach main
git merge -q --no-ff pr -m merge -m "$D"
check HEAD^1
parts --landed
