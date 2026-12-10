#!/bin/bash
# Contract 4.4.3: the change's tip is HEAD, or, when HEAD is a merge whose first parent the base has, its second parent.
# A pull request branch whose own head is such a merge (a reviewed feature branch merged --no-ff into a branch cut
# from main, with an edit made in the merge) is judged by the second parent, not by what it lands.
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s4
git switch -qc feat; printf 'a\nb\n' > f.py; git commit -qam feature
review f.py
git switch -qc pr main
git merge -q --no-ff --no-commit feat; printf 'a\nb\nunreviewed\n' > f.py; git add f.py; git commit -qm "merge feat, with an edit"
echo "== the branch head checked locally (HEAD = the merge whose first parent main has)"
check main 4
levels --declare-from $W/desc.md --author jane --base main
echo "== the same branch as GitHub's CI sees it: a merge preview of main and the branch head"
git switch -q --detach main; git merge -q --no-ff pr -m preview
check HEAD^1 4
