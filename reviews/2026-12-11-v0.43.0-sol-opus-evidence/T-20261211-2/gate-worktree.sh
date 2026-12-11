#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo gate
printf 'base\n' > one.txt
mkdir .github
gate=.github/aisignoff-gate.toml
cat > "$area/valid" <<'TOML'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
TOML
printf 'version = 1\n[[unexpected]]\n' > "$gate"
commit 'Broken gate on the default branch'
git switch -qc feature
cp "$area/valid" "$gate"
printf '\nunknown-key = true\n' >> "$gate"
commit 'Unusable gate replacement'
printf '\nClean checkout of committed change\n'
prcheck main
printf '\nSame committed change with its work-tree gate repaired\n'
cp "$area/valid" "$gate"
git status --short
prcheck main
printf '\nLanded check ignores the gate\n'
git restore "$gate"
git switch -q main
git merge -q --no-ff -F "$area/message" feature
check
git switch -qc next
printf 'more\n' >> one.txt
commit 'Next change'
printf '\nNext pull request\n'
prcheck main
