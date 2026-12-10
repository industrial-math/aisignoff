#!/usr/bin/env bash
source "$(dirname -- "$0")/repo-lib.sh"
gate=.github/aisignoff-gate.toml
repo gate-remove
cp "$gate" ../gate-fixture.toml
printf '[[\n' > "$gate"
printf 'code\n' > file.txt
commit 'Malformed default gate'
git switch -qc repair
git rm -q "$gate"
commit 'Remove broken repository gate'
capture 'Delete broken gate, with no remote or org default' lint main
mkdir -p .github
cp ../gate-fixture.toml "$gate"
commit 'Replace malformed gate with a valid standalone gate'
capture 'Replace broken gate' lint main
repo gate-required
printf 'code\n' > file.txt
commit 'Valid standalone gate'
git switch -qc bad
sed -i 's/inherit = false/inherit = "required"/' "$gate"
commit 'Require absent default'
capture 'Proposed gate requires a nonexistent org default' lint main
git switch -q main
git merge -q --ff-only bad
git switch -qc recovery
sed -i 's/inherit = "required"/inherit = false/' "$gate"
commit 'Disable unavailable default'
capture 'Repair landed gate that requires a nonexistent org default' lint main
