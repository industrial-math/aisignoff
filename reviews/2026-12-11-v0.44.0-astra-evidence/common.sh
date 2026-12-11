set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHON_CPU_COUNT=2
unset GITHUB_REF GITHUB_EVENT_PATH GH_TOKEN GITHUB_TOKEN AISIGNOFF_NO_CACHE
A=/workspace/python/aisignoff/.venv/bin/aisignoff
S=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[[ "$S" == /tmp/v044-review/T-20261211-4 ]] || { echo "Set S guard to your absolute scratch path"; exit 1; }
export TMPDIR="$S"
G=.github/aisignoff-gate.toml
D=$'AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane'
X=$'AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H0\nReviewed-by: Jane'
newrepo(){
 local repo
 repo=$(mktemp -d "$S/r.XXXXXX")
 git init -q -b main "$repo"
 git -C "$repo" config user.name Jane
 git -C "$repo" config user.email jane@example.org
 git -C "$repo" config commit.gpgsign false
 cd "$repo" || exit 1
 mkdir .github reviews
 cat > SIGNOFF.toml <<'END'
version = 4
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Jane"
[history]
enabled = true
END
}
commit(){ git add -A; git commit -qm "$1" -m "${2-$D}"; }
lint(){ local rc=0; "$A" lint "$@" || rc=$?; echo "lint=$rc"; }
check(){ lint --declare-from - --base "${1-main}" <<<"${2-$D}"; }
parts(){ "$A" report --json "$@" | python3 -c '
import sys,json
d=json.load(sys.stdin)
if "pull_request" in d:
 r=d["pull_request"];print("PR",*(r.get(k) for k in ("AI-Generation","Human-Review","AI-Review","errors")))
for f in d["files"]:
 if f["path"].startswith(".github/"):continue
 for p in f.get("parts",[f]):
  print(f["path"],p.get("runs"),*(p[k] for k in ("AI-Generation","Human-Review","AI-Review","Findings")),p.get("AI-Reviewed-by"),p.get("errors"))'; }
self(){ "$A" attest --self -a A1 --findings "${2-minor}" --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to "reviews/$1.toml"; }
