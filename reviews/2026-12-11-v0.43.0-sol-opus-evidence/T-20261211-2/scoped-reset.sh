#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo reset
printf 'first owner\n' > one.txt
printf 'outside the review\n' > two.txt
commit first
printf 'second owner\n' >> one.txt
commit second
last_code=$(git rev-parse HEAD)
"$tool" attest one.txt -a A1 --findings minor --ai-reviewed-by 'Independent Reviewer' --to reviews/good.toml
commit 'Good review of the whole first file'
review=$(git rev-parse HEAD)
printf '\nBefore reset\n'
"$tool" report --json | lines one.txt two.txt
printf 'ai-reviews-since = "%s"\n' "$review" >> SIGNOFF.toml
commit 'Reset reviews'
printf '\nAfter reset\n'
"$tool" report --json | lines one.txt two.txt
git switch -qc review
printf '\nRe-record using the code change commit\n'
"$tool" attest --commit "$last_code" -a A1 --findings minor --ai-reviewed-by 'Independent Reviewer' --to reviews/by-commit.toml
commit 'Review of second code commit'
prcheck
preview | lines one.txt two.txt
git rm -q reviews/by-commit.toml
"$tool" attest one.txt -a A1 --findings minor --ai-reviewed-by 'Independent Reviewer' --to reviews/by-content.toml
commit 'Review of original file content'
printf '\nRe-record using the original blob target\n'
prcheck
preview | lines one.txt two.txt
