#!/bin/bash
# Two reviewers record A2 reviews of one change (each a file). Per line, each file shows its reviewer. The change "as a
# whole" (report --json pull_request.declaration, which the gate judges for "**") names only one of them, picked by the
# record files' paths, the order 0.41 gave up for "recorded at once" (contract 5.5).
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s7
git switch -qc pr; printf 'a\nb\n' > f.py; printf 'x\ny\n' > g.py; git commit -qam change
mkdir -p reviews; printf r > reviews/a.md; printf r > reviews/b.md; git add -A; git commit -qm reports
$AIS attest --self -a A2 --findings major --to reviews/a.toml --ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/a.md" f.py >/dev/null
$AIS attest --self -a A2 --findings none --to reviews/b.toml --ai-reviewed-by "Claude Fable 5 (Anthropic), reviews/b.md" g.py >/dev/null
git add -A; git commit -qm reviews
desc
timeout 60 $AIS report --json --declare-from $W/desc.md --author jane --base main </dev/null | python3 -I -c '
import json,sys; d=json.load(sys.stdin); p=d["pull_request"]
print("pull_request:", json.dumps({k:v for k,v in (p.get("declaration") or p).items() if k.startswith("AI-")}))'
