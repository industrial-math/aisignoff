#!/bin/bash
# A merge from the base branch after the review whose resolution applies the change's reviewed edit to another
# place (here: the else branch instead of the admin branch) passes: the change's diff is compared by the lines it
# removes and adds "without their line numbers" (contract 4.4.3), so the same -/+ lines elsewhere compare equal.
. /tmp/v040-review/T-20261210-3/lib.sh
mkrepo /tmp/v040-review/T-20261210-3/repo-e >/dev/null
printf 'def f(user):\n    if user.is_admin:\n        pass\n    else:\n        pass\n    return 1\n' > f.py
git commit -qam $'base f\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane'
git switch -qc pr
printf 'def f(user):\n    if user.is_admin:\n        delete_everything()\n    else:\n        pass\n    return 1\n' > f.py
git commit -qam "change"
mkdir -p reviews; echo report > reviews/r.md
record reviews/r.toml A2 none "GPT Sol 6 (OpenAI), reviews/r.md"; git add reviews; git commit -qm "review"
echo "== reviewed:"; preview | tail -1
git switch -q main; printf 'y\n' > g.py; git commit -qam $'base moves on\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane'
git switch -q pr
git merge -q --no-commit --no-ff main 2>/dev/null
printf 'def f(user):\n    if user.is_admin:\n        pass\n    else:\n        delete_everything()\n    return 1\n' > f.py
git add f.py; git commit -qm "Merge branch 'main' into pr"
echo "== f.py after the 'merge from the base branch':"; sed 's/^/    /' f.py
preview
