#!/bin/bash
# section 8 lists GH_TOKEN/GITHUB_TOKEN for pr-body only; lint --declare-from (the gate) reads the organisation's
# default through gh / GitHub's API with them too (gate.py:_org_default -> prbody.fetch_github)
source /tmp/contract-review/T-20261209-1/lib.sh
R=$D/genv; newrepo $R; printf 'a\n' > $R/f.txt; commit $R init "$MSG3"
git -C $R remote add origin https://github.com/example-org/example-repo.git
git -C $R switch -q -c pr; printf 'b\n' >> $R/f.txt; commit $R edit "$MSG1"
printf 'Title\n\nAI-Generation: G1\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H2\nAI-Review: A0\n' > $D/genv-desc.md
cd $R
for e in "PATH=/usr/bin:/bin" "PATH=/usr/bin:/bin GH_TOKEN=x" "PATH=/usr/bin:/bin HTTPS_PROXY=http://127.0.0.1:9"; do
  echo "== $e"; env $e $AIS lint --base main --declare-from $D/genv-desc.md --author Jane 2>&1 | tail -3; echo "exit ${PIPESTATUS[0]}"; done
