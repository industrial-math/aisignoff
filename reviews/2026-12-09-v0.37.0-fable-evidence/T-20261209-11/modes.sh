#!/bin/bash
# Static and history mode (contract 4.5): the switch, and the fallback outside a git work tree.
. /tmp/v037-review/T-20261209-11/lib.sh
HEADN=4
echo "=== history -> static: enabled = false, annotation without AI-Review (as history mode requires it)"
new m1; sed -i 's/enabled = true/enabled = false/' SIGNOFF.toml; run lint
echo "--- and with the [history] table deleted"
sed -i '/\[history\]/,$d' SIGNOFF.toml; run lint
echo "=== history -> static with a [[commits]] entry left"
new m2; printf '\n[[commits]]\ncommit = "%s"\nHuman-Review = "H3"\nReviewed-by = "Jane"\n' $PR1 >> SIGNOFF.toml; sed -i 's/enabled = true/enabled = false/' SIGNOFF.toml; run lint
echo "=== static -> history with AI-Review = A0 left in the annotation"
new m3; sed -i 's/Reviewed-by = "Jane"/Reviewed-by = "Jane"\nAI-Review = "A0"/' SIGNOFF.toml; run lint
echo "=== history mode outside a git work tree (git archive): the same SIGNOFF.toml, no AI-Review in the annotation"
new m4; rm -rf $S/m4x; mkdir $S/m4x; git archive HEAD | tar -x -C $S/m4x; cd $S/m4x
run lint; run lint --strict
$A report --json | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  mode:", d["mode"], [ (f["path"],f["AI-Review"],f["Findings"]) for f in d["files"]])'
echo "=== real static mode: annotation without AI-Review"
new m5; sed -i '/\[history\]/,$d' SIGNOFF.toml; rm -rf .git; run lint
