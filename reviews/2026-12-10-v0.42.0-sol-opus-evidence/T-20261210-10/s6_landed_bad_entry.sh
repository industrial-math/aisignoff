#!/bin/bash
# A record file lands past the check with one good self entry and one whose path the history never had (a typo).
# What does plain lint say, and which ways out are there?
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s6
git switch -qc pr; printf 'a\nb\n' > f.py; git commit -qam change
mkdir -p reviews; printf 'report\n' > reviews/r.md
B=$(git rev-parse HEAD:f.py)
cat > reviews/r.toml <<T
[[attestations]]
commit = "self"
path = "f.py"
blob = "$B"
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI), reviews/r.md"
AI-Review-Findings = "none"

[[attestations]]
commit = "self"
path = "src/f.py"
blob = "$B"
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI), reviews/r.md"
AI-Review-Findings = "none"
T
git add -A; git commit -qm review
check main 3
git switch -q main; git merge -q --no-ff pr -m "Change (#2)"$'\n\n'"$DESC"
echo "== landed past the check: plain lint"
timeout 60 $AIS lint </dev/null > $W/o 2>&1; echo "lint exit $?"; sed 's/^/    /' $W/o | head -4
echo "== a pull request that deletes the record file"
git switch -qc fix; git rm -q reviews/r.toml; git commit -qm "drop the record"
check main 3
echo "== starting fresh (ai-reviews-since = the landing commit, a direct commit)"
git switch -q main; L=$(git rev-parse HEAD)
printf 'ai-reviews-since = "%s"\n' $L >> SIGNOFF.toml; git commit -qam $'start fresh\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane'
timeout 60 $AIS lint </dev/null > $W/o 2>&1; echo "lint exit $?"; sed 's/^/    /' $W/o | head -4
