#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo add-only
mkdir reviews
printf 'initial\n' > one.txt
commit base
"$tool" attest --commit HEAD -a A1 --findings major --ai-reviewed-by 'Independent Reviewer' --to reviews/r.toml
commit record
base=$(git rev-parse HEAD)
git switch -qc feature
sed -i 's/"major"/"none"/' reviews/r.toml
printf 'separate change\n' > two.txt
commit 'Change and edit an existing record'
printf '\nClean checkout of committed change\n'
prcheck
printf '\nThe same commit with a local copy of the previous review\n'
git show "$base:reviews/r.toml" > reviews/r.toml
git status --short
prcheck
preview | lines one.txt
printf '\nLanded from committed bytes\n'
git restore reviews/r.toml
git switch -q main
git merge -q --no-ff -F "$area/message" feature
"$tool" report --landed --json | lines one.txt
