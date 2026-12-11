#!/bin/bash
# A record entry with commit and path, where the file was renamed after the commit: which name does path mean?
# Contract 5.3 and the normative pages don't say; attest --commit writes the name in the commit (0.43).
. /tmp/v043-review/T-20261211-1/lib.sh
R=/tmp/v043-review/T-20261211-1/r7; newrepo $R
signoff; printf 'a\n' > old.py; commit init
printf 'a\nb\n' > old.py; commit 'X: adds b'; X=$(git rev-parse HEAD)
git mv old.py new.py; commit 'rename'
mkdir -p reviews; echo r > reviews/r.md
for name in old.py new.py; do
mkdir -p reviews; echo r > reviews/r.md
cat > reviews/r.toml <<T
[[attestations]]
commit = "$X"
path = "$name"
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI), reviews/r.md"
AI-Review-Findings = "major"
T
git add -A; git commit -q -m "record path=$name"
echo "== commit = X, path = \"$name\""
$A lint 2>&1 | grep -v '^$' | head -3; lines | grep '^new.py'
git reset -q --hard HEAD~1
done
echo "== what attest --commit writes"; mkdir -p reviews; echo r > reviews/r.md
$A attest --commit $X -a A2 --findings none --finding major=new.py --ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/r.md" --to reviews/w.toml 2>&1 | head -2; grep path reviews/w.toml
