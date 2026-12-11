#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo rename
seq 1 24 > old.txt
commit start
git switch -qc feature
sed -i '4s/^/feature /' old.txt
commit edit
"$tool" attest --self old.txt -a A1 --findings major --ai-reviewed-by 'Independent Reviewer' --to reviews/r.toml
commit record
printf '\nBranch check\n'
prcheck main
preview main | lines old.txt
git switch -q main
git mv old.txt new.txt
commit rename
destination=$(git rev-parse HEAD)
git switch -qc merge-landing
git merge -q --no-ff -F "$area/message" feature
printf '\nGit result at the renamed path\n'
git diff HEAD^1 HEAD -- new.txt
printf '\nMerge preview against HEAD^1\n'
prcheck HEAD^1
preview HEAD^1 | lines new.txt
printf '\nLanded merge\n'
check --landed
"$tool" report --landed --json | lines new.txt
git switch -qc squash-landing "$destination"
git merge -q --squash feature
git commit -qF "$area/message"
printf '\nLanded squash\n'
check --landed
"$tool" report --landed --json | lines new.txt
