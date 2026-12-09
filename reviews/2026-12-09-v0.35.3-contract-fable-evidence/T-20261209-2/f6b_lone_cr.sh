#!/bin/bash
# A lone CR before a fence: CommonMark breaks the line there (the fence opens, A2 is code); 4.3 doesn't, so A2 counts.
cd "$(dirname "$0")"; source lib.sh
printf 'AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n\nExample:\r```\nAI-Review: A2\nAI-Reviewed-by: GPT-6 (OpenAI), https://example.org/r.md\nAI-Review-Findings: none\n```\n' > f6b_desc.md
echo "== CommonMark:"; node render.mjs f6b_desc.md
new_repo f6b; pr_check f6b f6b_desc.md jane
