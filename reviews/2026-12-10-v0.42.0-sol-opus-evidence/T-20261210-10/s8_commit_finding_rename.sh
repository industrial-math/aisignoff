#!/bin/bash
# attest --commit X --finding: X landed f.py and g.py; f.py was renamed to h.py since. Which names does --finding take,
# and does the per-file entry follow the rename?
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s8
git switch -qc pr; printf 'a\nb\n' > f.py; printf 'x\ny\n' > g.py; git commit -qam change
git switch -q main; git merge -q --no-ff pr -m "Change (#2)"$'\n\n'"$DESC"; X=$(git rev-parse HEAD)
git switch -qc mv; git mv f.py h.py; git commit -qm mv
git switch -q main; git merge -q --no-ff mv -m "Rename (#3)"$'\n\n'"$DESC"
git switch -qc rv; mkdir -p reviews; printf r > reviews/r.md; git add -A; git commit -qm report
echo "== --finding with the current name h.py"
timeout 60 $AIS attest --commit $X -a A2 --findings none --finding major=h.py --to reviews/r.toml --ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/r.md" </dev/null 2>&1 | sed 's/^/    /'
echo "== --finding with the name at the commit, f.py"
timeout 60 $AIS attest --commit $X -a A2 --findings none --finding major=f.py --to reviews/r.toml --ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/r.md" </dev/null 2>&1 | sed 's/^/    /'
git add -A; git commit -qm review
check main 3
git switch -q main; git merge -q --no-ff rv -m "Review (#4)"
levels
