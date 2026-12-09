# helpers for the scratch tests of T-20261209-3
A=/workspace/python/aisignoff/.venv/bin/aisignoff
S=/tmp/contract-review/T-20261209-3
unset GITHUB_REF GITHUB_EVENT_PATH
export AISIGNOFF_NO_CACHE=1

newrepo() {  # newrepo DIR: fresh repo on main
  rm -rf "$1"; mkdir -p "$1"
  git -C "$1" init -q -b main
  git -C "$1" config user.name Tester
  git -C "$1" config user.email t@example.org
  git -C "$1" config commit.gpgsign false
}

commit() {  # commit DIR MESSAGE
  git -C "$1" add -A
  git -C "$1" commit -q --allow-empty -m "$2"
}

run() {  # run ARGS...: show the command, its output and exit code
  echo "\$ aisignoff $*"
  "$A" "$@" 2>&1 | sed 's/^/    /'
  echo "    -> exit ${PIPESTATUS[0]}"
}

DECL='AI-Generation: G0
Human-Review: H1
Reviewed-by: Tester
AI-Review: A0'

HIST_TOML='version = 4

[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H1"
Reviewed-by = "Tester"

[history]
default-branch = "main"
'
