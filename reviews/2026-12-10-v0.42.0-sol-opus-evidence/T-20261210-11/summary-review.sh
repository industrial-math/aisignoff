#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/repro-lib.sh"
printf 'base\n' > app.py
commit base
git switch -qc pr
printf 'changed\n' > app.py
commit change
"$AI" attest --self -a A1 --findings major --ai-reviewed-by 'First reviewer' --to reviews/a.toml
"$AI" attest --self -a A1 --findings none --ai-reviewed-by 'Second reviewer' --to reviews/z.toml
commit 'Record both reviews'
printf 'Records:\n'
rg '^AI-Review' reviews/*.toml
"$AI" report --json --declare-from "$DESC" --base main | "$PY" -c '
import json, sys
pr = json.load(sys.stdin)["pull_request"]
print("pull_request", {k: pr[k] for k in ("AI-Review", "AI-Reviewed-by", "AI-Review-Findings")})'
lines app.py --declare-from "$DESC" --base main
for method in merge squash; do
    git switch -q -c "$method" main
    if [[ $method == merge ]]; then
        git merge -q --no-ff -m 'Land the change' -m "$(cat "$DESC")" pr
    else
        git merge -q --squash pr
        commit 'Land the change'
    fi
    check "landed $method" --landed
    lines app.py --landed
done
