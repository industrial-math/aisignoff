#!/bin/bash
# A commit with content after the review fails; the same content folded into an earlier commit
# (git commit --fixup + rebase --autosquash, the usual way to address review comments) passes.
. /tmp/v040-review/T-20261210-3/lib.sh
mkrepo /tmp/v040-review/T-20261210-3/repo-a >/dev/null
git switch -qc pr
printf 'a\nb\nc\nreviewed()\n' > f.py; git commit -qam "change"
mkdir -p reviews; echo report > reviews/r.md
record reviews/r.toml A2 none "GPT Sol 6 (OpenAI), reviews/r.md"
git add reviews; git commit -qm "review"
echo "== 1. reviewed, review is the last commit"; preview
printf 'a\nb\nc\nreviewed()\nnot_reviewed()\n' > f.py; git commit -qam "fixup! change"
echo "== 2. fixup commit pushed after the review"; preview
GIT_SEQUENCE_EDITOR=: git rebase -q -i --autosquash main
echo "== 3. same content, autosquashed into the change (review still last)"; git log --oneline main..HEAD | sed 's/^/    /'; preview
echo "== f.py as it lands:"; cat f.py | sed 's/^/    /'
