#!/bin/bash
# Ways out of wrong landed states (contract 4.4.4, 4.4.8, limitations "A record file that can't be read").
. /tmp/v037-review/T-20261209-11/lib.sh
echo "=== 1. a record file that can't be read has landed"
new w1
printf '[[attestations]]\ncommit = "%s"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol 6.2 (OpenAI), x"\nAI-Review-Findings = "none"\nNote = "oops"\n' $PR1 > reviews/bad.toml
c "Bad record (#2)"
run lint
git switch -qc fix; git rm -q reviews/bad.toml; c "Delete the bad record"
echo "--- pull request that deletes it, and nothing else (empty description, then a declared one)"
run lint --declare-from $S/empty.md --author jane --base main
run lint --declare-from $S/decl.md --author jane --base main
echo "=== 2. a record that names a commit that was never there has landed, next to an entry that covers lines"
new w2
printf '[[attestations]]\ncommit = "%s"\nAI-Review = "A3"\nAI-Reviewed-by = "GPT Sol 6.2 (OpenAI), x"\nAI-Review-Findings = "none"\n\n[[attestations]]\ncommit = "%s"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol 6.2 (OpenAI), x"\nAI-Review-Findings = "none"\n' 1111111111111111111111111111111111111111 $PR1 > reviews/r.toml
c "Record (#2)"; R=$(git rev-parse HEAD)
run lint
run gc --dry-run
git switch -qc fix; git rm -q reviews/r.toml; c "Delete the record"
run lint --declare-from $S/empty.md --author jane --base main
git switch -q main
echo "--- with ai-reviews-since at the commit that added it"
sed -i "s/enabled = true/enabled = true\nai-reviews-since = \"$R\"/" SIGNOFF.toml; c "Start fresh"$'\n\n'"$DECL"
run lint
run gc --dry-run
git switch -qc fix2; git rm -q reviews/r.toml; c "Delete the record"
run lint --declare-from $S/empty.md --author jane --base main
echo "=== 3. a wrong person's attestation in SIGNOFF.toml (H3 instead of H2), removed by a direct commit"
new w3
$A attest a.py -H H3 --reviewed-by "Jane" >/dev/null; c "Attest"$'\n\n'"$DECL"
$A report --files | grep a.py
python3 - <<'P'
import re;s=open('SIGNOFF.toml').read();s=s[:s.index('[[attestations]]')];open('SIGNOFF.toml','w').write(s)
P
c "Withdraw the attestation"$'\n\n'"$DECL"
run lint; $A report --files | grep a.py
