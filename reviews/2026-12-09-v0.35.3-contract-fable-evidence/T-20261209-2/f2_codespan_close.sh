#!/bin/bash
# Finding: a "-->" inside inline code on the line where a comment opens doesn't close it (code), though 4.3 says
# a comment "closes at the next -->" and exempts only the *opening* <!-- inside inline code. The visible
# "AI-Review: A0" below is then dropped, and the conflicting A2 passes without the "conflicting" error.
cd "$(dirname "$0")"; source lib.sh
cat > f2_desc.md <<'M'
AI-Generation: G0
Human-Review: H1
Reviewed-by: Jane

<!-- the template's comments end with `-->`
AI-Review: A0

-->
AI-Review: A2
AI-Reviewed-by: GPT-6 (OpenAI), https://example.org/review.md
AI-Review-Findings: none
M
echo "== CommonMark rendering (micromark 4):"; node render.mjs f2_desc.md
echo "== landed"; new_repo f2_repo; { printf 'Some change\n\n'; cat f2_desc.md; } > f2_msg.txt; land f2_repo f2_msg.txt; landed_result f2_repo
echo "== before the merge"; new_repo f2_pr; pr_check f2_pr f2_desc.md jane
echo "== control: the same without backticks (comment closes on its own line, A0 counts)"
sed 's/`-->`/-->/' f2_desc.md > f2b_desc.md; new_repo f2b_pr; pr_check f2b_pr f2b_desc.md jane
