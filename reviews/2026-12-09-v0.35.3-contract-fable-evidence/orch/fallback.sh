#!/bin/bash
# History mode on the same files with and without .git: the fallback to the annotations (contract 4.5.2).
A=/workspace/python/aisignoff/.venv/bin/aisignoff
R=/tmp/contract-review/orch/fb; rm -rf "$R" "$R-export"; mkdir -p "$R"; cd "$R"
git init -q -b main .; git config user.name t; git config user.email t@e.org; git config commit.gpgsign false
printf 'version = 4\n[history]\nenabled = true\n\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H3"\nReviewed-by = "Jane"\n' > SIGNOFF.toml
printf 'x\n' > code.txt; git add -A
git commit -q -m "a partial declaration: an error in history mode" -m "AI-Generation: G3"
echo "--- in the work tree"; $A lint >/dev/null 2>&1; echo "lint exit $?"; $A lint 2>&1 | head -3
cp -r "$R" "$R-export"; rm -rf "$R-export/.git"; cd "$R-export"; export GIT_CEILING_DIRECTORIES=/tmp
echo "--- the same files without .git"; $A lint; echo "lint exit $?"; $A lint --strict >/dev/null 2>&1; echo "lint --strict exit $?"
$A report --json 2>/dev/null | python3 -c "import json,sys; d=json.load(sys.stdin); print('mode', d.get('mode'), [(f['path'],f.get('AI-Generation'),f.get('Human-Review')) for f in d['files']])"
