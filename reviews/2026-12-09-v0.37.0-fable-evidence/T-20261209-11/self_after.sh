#!/bin/bash
# A change's `self` record and what the author pushes to the branch after the review.
. /tmp/v037-review/T-20261209-11/lib.sh
HEADN=12
new sa; git switch -qc pr
printf 'p1\np2\n' > p.py; c "Work"
# the reviewer reviews the branch as it is now and commits the record and the report
echo "report: one minor finding in p.py" > reviews/pr2.md
$A attest --self -a A2 --findings minor --ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/pr2.md" --to reviews/pr2.toml >/dev/null
cat reviews/pr2.toml; c "Review"
# afterwards the author fixes the finding and adds a file the reviewer never saw
printf 'p1\np2 fixed\n' > p.py; printf 'q1\nq2\nq3\n' > q.py; c "Fix the finding, add q"
printf 'AI-Generation: G3\nAssisted-by: Claude Opus 5 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n' > $S/d.md
echo "--- the check before the merge"
run lint --declare-from $S/d.md --author jane --base main
git switch -q main; git merge -q --squash pr; c "$(printf 'Add p and q (#2)\n\n'; cat $S/d.md)"
echo "--- landed"
run lint
$A report --json | python3 -c 'import json,sys
for f in json.load(sys.stdin)["files"]:
    for p in f["parts"]: print("  ",f["path"],p["runs"],p["AI-Generation"],p["Human-Review"],p["AI-Review"],p["Findings"],p["AI-Reviewed-by"])'
