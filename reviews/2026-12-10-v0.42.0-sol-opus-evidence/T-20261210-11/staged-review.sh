#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/repro-lib.sh"
printf 'base\n' > app.py
commit base
git switch -qc pr
printf 'reviewed\n' > app.py
commit change
printf 'staged and unreviewed\n' > app.py
git add app.py
printf 'reviewed\n' > app.py
printf 'Git status shows changes in both index and work tree:\n'
git status --short
printf 'HEAD and index blobs: '
git rev-parse HEAD:app.py :app.py | paste -sd ' '
status_cmd "$AI" attest --self -a A1 --findings none --ai-reviewed-by 'Independent reviewer' --to reviews/pr.toml
sed -n '/^blob =/p' reviews/pr.toml
