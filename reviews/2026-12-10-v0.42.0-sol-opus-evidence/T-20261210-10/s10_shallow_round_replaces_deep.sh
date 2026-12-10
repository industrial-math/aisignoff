#!/bin/bash
# Before the merge: an A3 review finds "critical" in f.py; the author fixes f.py; an A1 session records a new round.
# attest --self removes the A3 entry (another content) whatever the depths, and the change lands A1 F0.
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s10
git switch -qc pr; printf 'a\nb\n' > f.py; git commit -qam change
LEVEL=A3 FIND=critical review f.py
mkdir -p reviews/r0-evidence; printf t > reviews/r0-evidence/t.sh; git add -A; git commit -qm evidence
printf 'a\nb fixed\n' > f.py; git commit -qam "fix the critical finding"
LEVEL=A1 FIND=none review f.py
check main 3
git switch -q main; git merge -q --no-ff pr -m "Change (#2)"$'\n\n'"$DESC"
echo "landed:"; levels
