# helpers: source me
AIS=/workspace/python/aisignoff/.venv/bin/aisignoff
D=/tmp/contract-review/T-20261209-1
newrepo() { # newrepo DIR
  rm -rf "$1"; mkdir -p "$1"; git -C "$1" init -q -b main
  git -C "$1" config user.name Tester; git -C "$1" config user.email t@example.org
  git -C "$1" config commit.gpgsign false
  cat > "$1/SIGNOFF.toml" <<'T'
version = 4
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Jane"
[history]
enabled = true
T
}
MSG3=$'\n\nAI-Generation: G3\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n'
MSG1=$'\n\nAI-Generation: G1\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H2\nReviewed-by: Jane\nAI-Review: A0\n'
MSG2=$'\n\nAI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H3\nReviewed-by: Jane\nAI-Review: A0\n'
commit() { # commit DIR SUBJECT BODY
  git -C "$1" add -A; git -C "$1" commit -q --allow-empty -m "$2$3"
}
# per-line summary of report --json
summ() { python3 -I -c '
import json,sys
d=json.load(sys.stdin)
for f in d["files"]:
    parts=f.get("parts") or []
    if not parts: print(f["path"], "file:", f.get("AI-Generation"), f.get("Human-Review"), f.get("errors")); continue
    for p in parts:
        print(f["path"], p.get("runs"), p.get("AI-Generation"), p.get("Human-Review"), p.get("AI-Review"), p.get("errors"))
'; }
