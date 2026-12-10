#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/repro-lib.sh"
printf 'setting = "safe"\n\n# separate context\n\noperation = f"{setting}/v1"\n' > app.py
commit base
git switch -qc pr
sed -i 's|/v1|/v2|' app.py
commit change
"$AI" attest --self -a A1 --findings none --ai-reviewed-by 'Independent reviewer' --to reviews/pr.toml app.py
commit review
"$PY" -c 'from app import operation; print("reviewed operation:", operation)'
git switch -q main
sed -i 's/"safe"/"different"/' app.py
commit 'Change the same file on main'
git switch -qc ci
git merge -q --no-ff -m 'CI preview' pr
printf 'recorded blob   %s\n' "$(git rev-parse pr:app.py)"
printf 'integrated blob %s\n' "$(git rev-parse HEAD:app.py)"
git diff --unified=0 pr HEAD -- app.py
"$PY" -c 'from app import operation; print("integrated operation:", operation)' 
check 'CI lint' --declare-from "$DESC" --base main
lines app.py --declare-from "$DESC" --base main
for method in merge squash; do
    git switch -q -c "$method" main
    if [[ $method == merge ]]; then
        git merge -q --no-ff -m 'Land the change' -m "$(cat "$DESC")" pr
    else
        git merge -q --squash pr
        commit 'Land the change'
    fi
    printf '%s tree %s\n' "$method" "$(git rev-parse HEAD^{tree})"
    check "landed $method" --landed
    lines app.py --landed
done
printf 'preview tree %s\n' "$(git rev-parse ci^{tree})"

git switch -qc sync pr
git merge -q --no-ff -m 'Sync from main' main
printf 'synced tree %s\n' "$(git rev-parse HEAD^{tree})"
check 'branch after sync from main' --declare-from "$DESC" --base main
