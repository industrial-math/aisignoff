#!/bin/bash
# A self record whose file the change renamed after the review lands past the check (a merge that doesn't wait for
# it, or the check isn't required). What does plain lint of the default branch say, and is there a way out by PR?
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s3
git switch -qc pr; printf 'a\nb\n' > f.py; printf 'x\ny\n' > g.py; git commit -qam change
review
git mv f.py h.py; git commit -qm "rename after the review"
git switch -q main; git merge -q --no-ff pr -m "Change (#2)"$'\n\n'"$DESC"
echo "== plain lint on the default branch after landing"
timeout 60 $AIS lint </dev/null > $W/o 2>&1; echo "lint exit $?"; sed 's/^/    /' $W/o | head -6
levels
echo "== a pull request that deletes the record file (r0.toml also reviews g.py, which it still covers)"
git switch -qc fix; git rm -q reviews/r0.toml; git commit -qm "drop the record"
check main 6
