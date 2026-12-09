#!/bin/bash
# Finding: 4.3's fence ("starts, after any whitespace, with three or more backticks") isn't CommonMark's: a ``` indented
# by 4+ spaces (or by a Unicode space such as U+2003) is no fence on GitHub, but opens one for aisignoff. aisignoff
# then hides what GitHub shows and reads what GitHub renders as code (the "closing" ``` opens a fence there).
cd "$(dirname "$0")"; source lib.sh
fence='```'
for indent in '    ' $' '; do
cat > f6_desc.md <<M
AI-Generation: G0
Human-Review: H1
Reviewed-by: Jane

Example of the old way:
${indent}${fence}
AI-Review: A0

$fence
AI-Review: A2
AI-Reviewed-by: GPT-6 (OpenAI), https://example.org/review.md
AI-Review-Findings: none
M
echo "===== indent $(printf %q "$indent")"; echo "== CommonMark rendering:"; node render.mjs f6_desc.md
echo "== before the merge"; new_repo f6_pr; pr_check f6_pr f6_desc.md jane
(cd f6_pr && $AIS report --json --declare-from ../f6_desc.md --author jane --base main | /workspace/python/aisignoff/.venv/bin/python -c '
import json,sys; d=json.load(sys.stdin)["pull_request"]; print({k: d[k] for k in ("AI-Review","AI-Reviewed-by","AI-Review-Findings","errors")})')
done
