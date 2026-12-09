#!/bin/bash
# Finding: 4.3 "Key lines and ticked level boxes in one message are an error"; a names key line (AI-Reviewed-by,
# Reviewed-by) next to ticked boxes is silently ignored instead, and the record names someone else.
cd "$(dirname "$0")"; source lib.sh
cat > f7_desc.md <<'M'
- [x] **G3** AI-autonomous
- [x] **Claude Opus 6** (Anthropic)
- [x] **H1** I ran the tests
- [x] **A1** A new AI session checked it. Model, if not one of the above:

AI-Reviewed-by: GPT-6 (OpenAI), new session
Reviewed-by: Bob Reviewer
AI-Review-Findings: none
M
echo "== landed"; new_repo f7; { printf 'x\n\n'; cat f7_desc.md; } > f7_msg.txt; land f7 f7_msg.txt; landed_result f7
echo "== before the merge"; new_repo f7p; pr_check f7p f7_desc.md jane
(cd f7p && $AIS report --json --declare-from ../f7_desc.md --author jane --base main | /workspace/python/aisignoff/.venv/bin/python -c '
import json,sys; d=json.load(sys.stdin)["pull_request"]; print({k: d[k] for k in ("Reviewed-by","AI-Review","AI-Reviewed-by","errors")})')
