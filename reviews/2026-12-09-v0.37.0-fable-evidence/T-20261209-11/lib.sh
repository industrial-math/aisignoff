export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 AISIGNOFF_NO_CACHE=1
export GIT_AUTHOR_NAME=Jane GIT_AUTHOR_EMAIL=jane@example.org GIT_COMMITTER_NAME=Jane GIT_COMMITTER_EMAIL=jane@example.org
A=/workspace/python/aisignoff/.venv/bin/aisignoff
S=/tmp/v037-review/T-20261209-11
T=0; tick(){ T=$((T+1)); export GIT_AUTHOR_DATE="2026-01-01T00:00:$(printf %02d $T)Z"; export GIT_COMMITTER_DATE="$GIT_AUTHOR_DATE"; }
c(){ tick; git add -A; git commit -q -m "$1"; }
DECL=$'AI-Generation: G0\nHuman-Review: H2\nReviewed-by: Jane'
new(){ rm -rf "$S/$1"; mkdir -p "$S/$1"; cd "$S/$1"; git init -q -b main; git config user.name Jane; git config user.email jane@example.org; git config commit.gpgsign false
printf 'version = 4\n%s\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n\n[history]\nenabled = true\n' "${2:-}" > SIGNOFF.toml
printf 'l1\nl2\n' > f.py; c "Start"$'\n\n'"$DECL"; mkdir -p reviews; printf 'a1\na2\n' > a.py; c "Add a (#1)"$'\n\n'"$DECL"; PR1=$(git rev-parse HEAD); }
run(){ echo "\$ aisignoff $*"; $A "$@" 2>&1 | head -${HEADN:-6}; echo "  -> exit ${PIPESTATUS[0]}"; }
printf '%s\n' "$DECL" > $S/decl.md; : > $S/empty.md
