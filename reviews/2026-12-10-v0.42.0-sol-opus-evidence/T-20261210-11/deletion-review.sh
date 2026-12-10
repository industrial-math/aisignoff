#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/repro-lib.sh"
mkdir .github
cat > .github/aisignoff-gate.toml <<'GATE'
version = 1
inherit = false

[[develop]]
path = "**"

[[review]]
path = "**"
min-ai = "A1"
GATE
printf 'keep\n' > keep.py
printf 'delete\n' > obsolete.py
commit base
git switch -qc deletion
git rm -q obsolete.py
commit 'Remove obsolete file'
git diff --name-status main...HEAD
check 'deletion-only PR' --declare-from "$DESC" --base main
status_cmd "$AI" attest --self -a A1 --findings none --ai-reviewed-by 'Independent reviewer' --to reviews/deletion.toml
# Try expressing a review without an extant path, in the old record format.
mkdir -p reviews
cat > reviews/deletion.toml <<'RECORD'
version = 1
[[attestations]]
commit = "self"
AI-Review = "A1"
AI-Reviewed-by = ["Independent reviewer"]
AI-Review-Findings = "none"
RECORD
commit 'Record a review of the deletion'
check 'deletion-only PR with a pathless review' --declare-from "$DESC" --base main
git switch -qc remove-gate main
git rm -q .github/aisignoff-gate.toml
commit 'Remove the gate'
check 'PR that deletes only the valid gate' --declare-from "$DESC" --base main
status_cmd "$AI" attest --self -a A1 --findings none --ai-reviewed-by 'Independent reviewer' --to reviews/gate.toml
