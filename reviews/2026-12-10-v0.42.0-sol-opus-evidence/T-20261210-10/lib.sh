# helpers: build throw-away repositories under /tmp/v042-review/T-20261210-10/work
AIS=/workspace/python/aisignoff/.venv/bin/aisignoff
W=/tmp/v042-review/T-20261210-10/work
unset GITHUB_REF GITHUB_EVENT_PATH GH_TOKEN GITHUB_TOKEN AISIGNOFF_NO_CACHE
export AISIGNOFF_NO_CACHE=1
newrepo() {  # newrepo NAME: a repository with [history] and a first commit on main
  R=$W/$1; rm -rf "$R"; mkdir -p "$R"; cd "$R"
  git init -q -b main .
  git config user.name Jane; git config user.email jane@example.org; git config commit.gpgsign false
  cat > SIGNOFF.toml <<'T'
version = 4
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Jane"
[history]
enabled = true
T
  printf 'a\n' > f.py; printf 'x\n' > g.py
  git add -A; git commit -qm $'init\n\nAI-Generation: G3\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane'
}
DESC=$'AI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H2\nReviewed-by: Jane'
desc() { printf '%s\n' "$DESC" > "$W/desc.md"; }
check() {  # check BASE: lint --declare-from; prints exit code and output
  desc; $AIS lint --declare-from "$W/desc.md" --author jane --base "${1:-main}" > "$W/out.txt" 2>&1; local rc=$?
  echo "lint --declare-from exit $rc"; sed 's/^/    /' "$W/out.txt" | head -${2:-15}
}
levels() {  # levels [ARGS]: G H A F per line of each file, from report --json
  desc
  $AIS report --json "$@" | python3 -I -c '
import json,sys
d=json.load(sys.stdin)
for f in d["files"]:
    if f["path"].startswith("reviews/") or f["path"]=="SIGNOFF.toml": continue
    out=[]
    for p in f.get("parts",[]):
        lv=" ".join(str(p.get(k) or "-") for k in ("AI-Generation","Human-Review","AI-Review"))+" "+str(p.get("Findings"))
        for a,b in p["runs"]: out += [lv]*(b-a+1)
    print("   ", f["path"], out)
'
}
review() {  # review FILE... : attest --self -a A2 --findings minor, with a report, committed
  mkdir -p reviews; n=$(ls reviews | wc -l); printf 'report\n' > reviews/r$n.md; git add reviews/r$n.md; git commit -qm "report $n"
  $AIS attest --self -a ${LEVEL:-A2} --findings ${FIND:-minor} --to reviews/r$n.toml --ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/r$n.md" "$@" 2>&1 | sed 's/^/    attest: /'
  git add reviews; git commit -qm "review $n"
}
