# helpers: source me. AIS = the tool
AIS=/workspace/python/aisignoff/.venv/bin/aisignoff
export AISIGNOFF_NO_CACHE=1
unset GITHUB_REF
new_repo() {  # new_repo DIR : repo with SIGNOFF.toml ([history]) and one declared base commit on main
  rm -rf "$1"; mkdir -p "$1"; git -C "$1" init -q -b main
  git -C "$1" config user.name Jane; git -C "$1" config user.email j@x; git -C "$1" config commit.gpgsign false
  printf 'version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\nReviewed-by = "Jane"\n[history]\nenabled = true\n' > "$1/SIGNOFF.toml"
  echo base > "$1/base.txt"
  git -C "$1" add -A; git -C "$1" commit -q -F - <<'M'
init

AI-Generation: G0
Human-Review: H0
Reviewed-by: Jane
AI-Review: A0
M
}
land() {  # land DIR MSGFILE [AUTHOR "Name <mail>"]: a commit on main adding f.txt with the message file as is
  echo "line $RANDOM" > "$1/f.txt"; git -C "$1" add -A
  if [ -n "$3" ]; then git -C "$1" -c core.commentChar=';' commit -q --cleanup=verbatim --author="$3" -F "$(realpath "$2")"
  else git -C "$1" commit -q --cleanup=verbatim -F "$(realpath "$2")"; fi
}
landed_result() {  # print lint output and the f.txt levels from report --json
  (cd "$1" && $AIS lint; echo "lint exit=$?")
  (cd "$1" && $AIS report --json | /workspace/python/aisignoff/.venv/bin/python -c '
import json,sys; d=json.load(sys.stdin)
for f in d["files"]:
    if f["path"]=="f.txt":
        for p in f.get("parts",[f]):
            print("f.txt:", {k:p.get(k) for k in ("AI-Generation","Assisted-by","Human-Review","Reviewed-by","AI-Review","AI-Reviewed-by","AI-Review-Findings","findings","errors")})
')
}
pr_check() {  # pr_check DIR DESCFILE AUTHOR : branch with a change, lint --declare-from
  git -C "$1" switch -q -c feature 2>/dev/null || git -C "$1" switch -q feature
  echo "pr $RANDOM" > "$1/g.txt"; git -C "$1" add -A; git -C "$1" commit -q -m "change"
  local d; d=$(realpath "$2"); (cd "$1" && $AIS lint --declare-from "$d" --author "$3" --base main; echo "lint --declare-from exit=$?")
}
