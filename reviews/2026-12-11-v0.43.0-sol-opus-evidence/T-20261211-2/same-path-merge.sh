#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo same-path
seq 1 24 > sample.txt
commit start
git switch -qc feature
sed -i '4s/^/feature /' sample.txt
commit edit
"$tool" attest --self sample.txt -a A1 --findings major --ai-reviewed-by 'Independent Reviewer' --to reviews/r.toml
commit record
git switch -q main
sed -i '20s/^/main /' sample.txt
commit 'Separate base edit'
git switch -qc merge-landing
git merge -q --no-ff -F "$area/message" feature
printf '\nMerge preview\n'
prcheck HEAD^1
preview HEAD^1 | lines sample.txt
printf '\nLanded merge\n'
"$tool" report --landed --json | lines sample.txt
git switch -qc squash-landing main
git merge -q --squash feature
git commit -qF "$area/message"
printf '\nLanded squash\n'
"$tool" report --landed --json | lines sample.txt
git switch -q feature
git merge -q --no-ff -m 'Sync from main' main
printf '\nSyncing base into feature changes the blob\n'
prcheck main
