#!/bin/bash
# Finding: a description that GitHub renders as "AI-Review: A0" is recorded as A2 with findings none.
# <!--> is a complete (empty) comment in CommonMark/HTML, but aisignoff reads it as an opener that runs to the
# next -->; an unclosed <!-- at the start of a line hides the rest of the document on GitHub, but counts as text.
cd "$(dirname "$0")"; source lib.sh
cat > f1_desc.md <<'M'
AI-Generation: G0
Human-Review: H1
Reviewed-by: Jane

<!-->
AI-Review: A0
<!-- end -->

<!-- reviewer's notes
AI-Review: A2
AI-Reviewed-by: GPT-6 (OpenAI), https://example.org/review.md
AI-Review-Findings: none
M
echo "== how CommonMark (micromark 4, as GitHub's cmark-gfm) renders it:"; node render.mjs f1_desc.md
echo "== landed as a commit message"
new_repo f1_repo; { printf 'Some change\n\n'; cat f1_desc.md; } > f1_msg.txt; land f1_repo f1_msg.txt; landed_result f1_repo
echo "== as a pull request description before the merge"
new_repo f1_pr; pr_check f1_pr f1_desc.md jane
(cd f1_pr && $AIS report --json --declare-from "$(realpath ../f1_desc.md)" --author jane --base main | /workspace/python/aisignoff/.venv/bin/python -c '
import json,sys; d=json.load(sys.stdin); print("pull_request:", {k: v for k, v in d.get("pull_request", {}).items() if k != "files"})')
