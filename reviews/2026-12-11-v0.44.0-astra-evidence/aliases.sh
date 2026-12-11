#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > a
echo blue > b
commit initial
first=$(git rev-parse HEAD)
git mv a c
commit 'red to c'
git mv b a
commit 'blue to a'
git switch -qc review
echo 'current files'
grep -H . a c
"$A" attest a --commit "$first" -a A1 --findings major --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to reviews/one.toml
cat reviews/one.toml
commit review
check
parts --declare-from - --base main <<<""
git switch -qc per main
"$A" attest --commit "$first" -a A1 --findings none --finding major=a --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to reviews/per.toml
cat reviews/per.toml
commit review
check
git switch -q main
git merge -q --no-ff per -m review
parts
