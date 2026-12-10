# helpers: build a throw-away repo with [history] and a branch "pr"
AIS=/workspace/python/aisignoff/.venv/bin/aisignoff
unset GITHUB_REF GITHUB_EVENT_PATH GH_TOKEN GITHUB_TOKEN
export AISIGNOFF_NO_CACHE=1
DESC=$'AI-Generation: G2\nAssisted-by: Claude Opus 5 (Anthropic)\nHuman-Review: H2\nReviewed-by: Jane\n'
mkrepo() {  # mkrepo DIR
  rm -rf "$1"; mkdir -p "$1"; cd "$1"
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
default-branch = "main"
T
  printf 'a\nb\nc\n' > f.py; printf 'x\n' > g.py
  git add -A; git commit -qm $'init\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane'
}
record() {  # record FILE LEVEL FINDINGS REVIEWER [path]
  { echo '[[attestations]]'; echo 'commit = "self"'; [ -n "$5" ] && echo "path = \"$5\"";
    echo "AI-Review = \"$2\""; echo "AI-Reviewed-by = \"$4\""; echo "AI-Review-Findings = \"$3\""; } > "$1"
}
preview() {  # lint before the merge, against main
  printf '%s' "$DESC" > /tmp/v040-review/T-20261210-3/desc.md
  $AIS lint --declare-from /tmp/v040-review/T-20261210-3/desc.md --author Jane --base main 2>&1 | grep -v '^$' | sed 's/^/    /'
  echo "    exit=${PIPESTATUS[0]}"
}
