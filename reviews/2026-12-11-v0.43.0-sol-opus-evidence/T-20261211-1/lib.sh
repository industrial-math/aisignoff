# helpers: build throw-away repos
set -u
A=/workspace/python/aisignoff/.venv/bin/aisignoff
unset GITHUB_REF GITHUB_EVENT_PATH GH_TOKEN GITHUB_TOKEN
export AISIGNOFF_NO_CACHE=1
newrepo() { # newrepo DIR
  rm -rf "$1"; mkdir -p "$1"; cd "$1"
  git init -q -b main .
  git config user.name Dev; git config user.email dev@example.org; git config commit.gpgsign false
  git remote add origin https://example.invalid/x/y.git 2>/dev/null || true
}
signoff() { cat > SIGNOFF.toml <<'T'
version = 4
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Jane"
[history]
enabled = true
default-branch = "main"
T
}
gatefile() { mkdir -p .github; cat > .github/aisignoff-gate.toml; }
DECL=$'AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n'
commit() { git add -A; git commit -q -m "$1" -m "$DECL"; }
commit_plain() { git add -A; git commit -q -m "$1"; }
desc() { printf '%s' "$DECL" > /tmp/v043-review/T-20261211-1/desc.md; echo /tmp/v043-review/T-20261211-1/desc.md; }
selfrec() { # selfrec FILE REC LEVEL FINDINGS REPORT
  local b; b=$(git rev-parse HEAD:"$1")
  cat >> "$2" <<T

[[attestations]]
commit = "self"
path = "$1"
blob = "$b"
AI-Review = "$3"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI), $5"
AI-Review-Findings = "$4"
T
}
lines() { # lines FILE : print levels per line from report --json
  $A report --json "$@" 2>/dev/null | python3 -I -c '
import json,sys
d=json.load(sys.stdin)
for f in d["files"]:
    for p in f.get("parts",[]) or []:
        print(f["path"], p.get("runs"), p.get("AI-Generation"), p.get("Human-Review"), p.get("AI-Review"), p.get("Findings"), p.get("AI-Reviewed-by"))
' 
}
