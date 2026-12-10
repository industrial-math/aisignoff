#!/usr/bin/env bash
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
AI=/workspace/python/aisignoff/.venv/bin/aisignoff
PY=/workspace/python/aisignoff/.venv/bin/python
export PYTHONDONTWRITEBYTECODE=1 AISIGNOFF_NO_CACHE=1 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
unset GITHUB_REF GITHUB_EVENT_PATH GH_TOKEN GITHUB_TOKEN
scratch=$(mktemp -d "$ROOT/repro.XXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
git init -q -b main
git config --local user.name Reviewer
git config --local user.email reviewer@example.invalid
git config --local commit.gpgsign false
DESC="$scratch/description.md"
printf 'AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Reviewer\n' > "$DESC"
printf 'version = 4\n\n[history]\ndefault-branch = "main"\n' > SIGNOFF.toml
ignore_description() { printf '/description.md\n' >> .git/info/exclude; }
ignore_description
commit() {
    git add -A
    git commit -qm "$1" -m "$(cat "$DESC")"
}
check() {
    local title="$1" code=0
    shift
    "$AI" lint "$@" > "$scratch/.git/lint-output" 2>&1 || code=$?
    printf '%s exit=%s\n' "$title" "$code"
    cat "$scratch/.git/lint-output"
    rm "$scratch/.git/lint-output"
}
status_cmd() {
    local code=0
    "$@" || code=$?
    printf 'exit=%s\n' "$code"
}
lines() {
    local path="$1"
    shift
    "$AI" report --json "$@" | "$PY" -c '
import json, sys
d = json.load(sys.stdin)
path = sys.argv[1]
for f in d["files"]:
    if f["path"] == path:
        for p in f["parts"]:
            print(path, p["runs"], p["AI-Review"], p["Findings"], p["AI-Reviewed-by"])
' "$path"
}
