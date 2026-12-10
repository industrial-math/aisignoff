#!/bin/bash
# A reviewed file is renamed (or deleted) on the branch after the review. The check names the stale entry and says
# "Delete it"; a new round with 'attest --self' doesn't remove it (contract 4.2.5: it removes only entries of the files
# it records), so the documented way on ("review it again and run attest --self") doesn't converge.
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s2
git switch -qc pr; printf 'a\nb\n' > f.py; printf 'x\ny\n' > g.py; git commit -qam change
review
echo "== after the review: f.py renamed to h.py on the branch"
git mv f.py h.py; git commit -qm rename
check main 6
echo "== a new round: attest --self (every file of the change)"
review
check main 6
cat reviews/r0.toml | sed 's/^/    r0.toml: /'
