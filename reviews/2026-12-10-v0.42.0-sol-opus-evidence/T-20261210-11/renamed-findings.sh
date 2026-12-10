#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/repro-lib.sh"
printf 'alpha\n' > old.py
printf 'beta\n' > other.py
commit base
printf 'landed alpha\n' >> old.py
printf 'landed beta\n' >> other.py
commit 'Change both files'
reviewed=$(git rev-parse HEAD)
git mv old.py new.py
commit 'Rename without edits'
git switch -qc review
git diff-tree --name-only -r "$reviewed^" "$reviewed"
status_cmd "$AI" attest --commit "$reviewed" -a A1 --findings none --finding major=old.py \
    --ai-reviewed-by 'Independent reviewer' --to reviews/old.toml
"$AI" attest --commit "$reviewed" -a A1 --findings none --finding major=other.py \
    --ai-reviewed-by 'Independent reviewer' --to reviews/review.toml
sed -n '/^path =/p' reviews/review.toml
commit review
check 'review PR' --declare-from "$DESC" --base main
git switch -q main
git merge -q --squash review
commit 'Land review'
lines new.py
lines other.py
git switch -qc hand-written
cat > reviews/historical.toml <<RECORD
version = 1
[[attestations]]
commit = "$reviewed"
path = "old.py"
AI-Review = "A1"
AI-Reviewed-by = ["Independent reviewer"]
AI-Review-Findings = "major"
RECORD
commit 'Review the commit under its historical path'
check 'preview of hand-written historical record' --declare-from "$DESC" --base main
lines new.py --declare-from "$DESC" --base main
