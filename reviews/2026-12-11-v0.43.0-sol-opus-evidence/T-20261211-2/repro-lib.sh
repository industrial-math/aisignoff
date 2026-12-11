#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHON_CPU_COUNT=2
unset GITHUB_REF GITHUB_EVENT_PATH
tool=/workspace/python/aisignoff/.venv/bin/aisignoff
scratch=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo() {
    area=$(mktemp -d "$scratch/$1.XXXXXX")
    git init -q -b main "$area/repo"
    cd "$area/repo"
    git config --local user.name Reviewer
    git config --local user.email reviewer@example.invalid
    git config --local commit.gpgsign false
    cat > SIGNOFF.toml <<'TOML'
version = 4
[history]
default-branch = "main"
undeclared = "error"
TOML
    printf 'AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Reviewer\n' > "$area/body"
    printf 'Landing\n\n' > "$area/message"
    cat "$area/body" >> "$area/message"
}
commit() {
    git add -A
    git commit -qm "$1" -m "$(cat "$area/body")"
}
check() {
    local status=0
    "$tool" lint "$@" || status=$?
    printf 'lint exit=%s\n' "$status"
}
preview() {
    "$tool" report --json --declare-from "$area/body" --base "${1:-main}"
}
prcheck() {
    check --declare-from "$area/body" --base "${1:-main}"
}
lines() {
    python3 -c 'import json,sys
d=json.load(sys.stdin)
for f in d["files"]:
    if f["path"] not in sys.argv[1:]: continue
    for p in f["parts"]:
        print(f["path"], p["runs"], p["AI-Generation"], p["Human-Review"], p["AI-Review"], p["Findings"])
if "pull_request" in d:
    p=d["pull_request"]
    print("PR:", p["AI-Review"], p.get("AI-Reviewed-by", []), p["errors"])
if d.get("problems"): print("problems:", d["problems"])
' "$@"
}
