#!/bin/bash
# Options whose documented scope ("with --tree", "with --base") isn't enforced, so they are silently ignored
AIS=/workspace/python/aisignoff/.venv/bin/aisignoff; export AISIGNOFF_NO_CACHE=1
H=/tmp/contract-review/T-20261209-5/repos/history; cd $H; git checkout -q feat
echo "--- report --weight lines (no --tree), first line:"; $AIS report --weight lines | head -1; echo "exit ${PIPESTATUS[0]}"
echo "--- report --html /tmp/.../r.html --json (no --tree): stdout:"; $AIS report --html /tmp/contract-review/T-20261209-5/r.html --json; echo "exit $?"
echo "--- lint --declare-from D --allow-protected-change (no --base):"; $AIS lint --declare-from ../desc_ok.md --author Jane --allow-protected-change >/dev/null; echo "exit $?"
echo "--- report --files --json: has a per-file line-text? keys of first file:"; $AIS report --files --json | python3 -c "import json,sys; print(sorted(json.load(sys.stdin)['files'][0]))"
echo "--- abbreviated options accepted (argparse prefix matching):"; $AIS report --tr --js >/dev/null; echo "report --tr --js exit $?"; $AIS lint --decl ../desc_ok.md --auth Jane >/dev/null; echo "lint --decl --auth exit $?"
git checkout -q main
