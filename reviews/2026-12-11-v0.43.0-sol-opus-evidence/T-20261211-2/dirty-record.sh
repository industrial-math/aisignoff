#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo dirty
printf 'base\n' > one.txt
commit base
git switch -qc feature
printf 'new\n' >> one.txt
commit feature
"$tool" attest --self one.txt -a A1 --findings none --ai-reviewed-by 'Independent Reviewer' --to reviews/r.toml
commit record
printf '\nClean checkout\n'
prcheck
printf '\nUnstaged invalid edit of the same record\n'
printf 'invalid TOML\n' > reviews/r.toml
prcheck
git restore reviews/r.toml
printf '\nUntracked invalid record\n'
printf 'invalid TOML\n' > reviews/draft.toml
prcheck
