#!/usr/bin/env bash
source "$(dirname -- "$0")/repo-lib.sh"
repo preview-rename
printf 'lead\nmiddle\nthird\nfourth\nfifth\n' > before.txt
commit Base
git switch -qc topic
sed -i 's/^middle$/reviewed edit/' before.txt
commit 'Change the original path'
attest_a1 --to reviews/topic.toml
commit 'Record review of original patch'
git switch -q main
git mv before.txt after.txt
commit 'Rename file on default branch'
git switch -qc preview
git merge -q --no-ff -m Preview topic
printf '\nLanding diff at preview\n'
git diff --name-status HEAD^1 HEAD
capture 'Hosted-style merge preview' lint HEAD^1
report HEAD^1 after.txt
preview_tree=$(git rev-parse HEAD^{tree})
git switch -q topic
git merge -q --no-ff -m 'Update branch from main' main
printf '\nSynchronized branch has the same tree\n'
test "$(git rev-parse HEAD^{tree})" = "$preview_tree"
git diff --name-status main HEAD
capture 'Explicit update of topic branch' lint main
