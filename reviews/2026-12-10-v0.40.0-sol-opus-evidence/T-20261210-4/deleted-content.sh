#!/usr/bin/env bash
source "$(dirname -- "$0")/repo-lib.sh"
repo deleted-content
printf 'first line\n' > removed.txt
printf 'original\n' > kept.txt
commit Base
git switch -qc topic
git rm -q removed.txt
printf 'reviewed\n' > kept.txt
commit 'Delete old file and edit retained file'
attest_a1 --to reviews/topic.toml
commit 'Record review'
review=$(git rev-parse HEAD)
git switch -q main
printf 'line never seen by reviewer\n' >> removed.txt
printf 'base work\n' > unrelated.txt
commit 'Add material to the file the PR deletes'
git switch -q topic
capture 'Synchronize and get modify/delete conflict' git merge --no-ff main
git rm -q removed.txt
commit 'Resolve conflict by deleting the updated file'
printf '\nDeleted before sync:\n'
git diff -U0 "$review^~1" "$review" -- removed.txt
printf '\nDeleted at landing:\n'
git diff -U0 main HEAD -- removed.txt
printf '\nOutside changes against first parent of the sync:\n'
git diff --name-only HEAD^1 HEAD
capture 'Lint accepts expanded deletion' lint main
