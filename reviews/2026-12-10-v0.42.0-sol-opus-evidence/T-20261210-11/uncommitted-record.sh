#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/repro-lib.sh"
mkdir .github
cat > .github/aisignoff-gate.toml <<'GATE'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
min-ai = "A1"
GATE
printf 'base\n' > app.py
commit base
git switch -qc pr
printf 'change\n' > app.py
commit change
check 'without record' --declare-from "$DESC" --base main
"$AI" attest --self -a A1 --findings none --ai-reviewed-by 'Independent reviewer' --to reviews/pr.toml
printf 'No record in HEAD; Git status:\n'
git ls-tree HEAD -- reviews/
git status --short
check 'with record in work tree only' --declare-from "$DESC" --base main
lines app.py --declare-from "$DESC" --base main
