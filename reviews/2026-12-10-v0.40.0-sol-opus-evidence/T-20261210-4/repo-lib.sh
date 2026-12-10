#!/usr/bin/env bash
set -euo pipefail
scratch=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
tool=/workspace/python/aisignoff/.venv/bin/aisignoff
project=/workspace/python/aisignoff
export PYTHONDONTWRITEBYTECODE=1 AISIGNOFF_NO_CACHE=1 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
unset GITHUB_REF GITHUB_EVENT_PATH GH_TOKEN GITHUB_TOKEN
repo() {
    local target
    target=$(mktemp -d "$scratch/$1.XXXXXX")
    git init -q -b main "$target"
    git -C "$target" config user.name Reviewer
    git -C "$target" config user.email reviewer@example.invalid
    git -C "$target" config commit.gpgsign false
    cd "$target"
    printf 'version = 4\n[history]\ndefault-branch = "main"\nignore-whitespace = false\n' > SIGNOFF.toml
    mkdir -p .github
    cat > .github/aisignoff-gate.toml <<'GATE'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
GATE
    body='AI-Generation: G0
Human-Review: H1
Reviewed-by: Reviewer'
}
commit() {
    git add -A
    git commit -qm "$1" -m "${2:-$body}"
}
capture() {
    local title=$1 code=0
    shift
    printf '\n%s\n' "$title"
    "$@" || code=$?
    printf 'exit=%s\n' "$code"
}
lint() {
    local rev=$1
    printf '%s\n' "$body" | "$tool" lint --declare-from - --base "$rev"
}
report() {
    local rev=$1 path=$2
    printf '%s\n' "$body" | "$tool" report --json --declare-from - --base "$rev" | python3 -c '
import json, sys
d = json.load(sys.stdin)
for f in d["files"]:
    if f["path"] == sys.argv[1]:
        print(f["path"], [(x["runs"], x["AI-Review"], x["Findings"]) for x in f.get("parts") or [dict(f, runs=[])]])
print("PR", d.get("pull_request"))
' "$path"
}
attest_a1() {
    "$tool" attest --self -a A1 --findings none --ai-reviewed-by "Example Reviewer 1" "$@"
}
