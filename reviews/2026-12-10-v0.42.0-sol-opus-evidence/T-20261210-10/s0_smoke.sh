#!/bin/bash
# smoke test of lib.sh: a change, its self review, preview, landed as merge
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s0
git switch -qc pr; printf 'a\nb\n' > f.py; git commit -qam change
review f.py
check main
echo "preview:"; levels --declare-from $W/desc.md --author jane --base main
git switch -q main; git merge -q --no-ff pr -m "Change (#2)"$'\n\n'"$DESC"
echo "landed:"; levels
