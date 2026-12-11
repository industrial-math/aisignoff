#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > a
commit initial
git switch -qc pr
echo blue > a
commit add
"$A" attest --self -a A2 --findings none --ai-reviewed-by 'GPT Sol 6 (OpenAI), new session, reviews/pr.md' --to reviews/test.toml
commit record
check
echo prose > reviews/pr.md
git ls-files --others --exclude-standard
check
