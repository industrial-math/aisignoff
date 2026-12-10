#!/bin/bash
# attest --commit X --finding major=g.py, where X landed f.py and g.py and f.py was renamed to h.py since: compare the
# lines' AI review with the same review recorded without --finding (one entry for the whole commit).
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s9
git switch -qc pr; printf 'a\nb\n' > f.py; printf 'x\ny\n' > g.py; git commit -qam change
git switch -q main; git merge -q --no-ff pr -m "Change (#2)"$'\n\n'"$DESC"; X=$(git rev-parse HEAD)
git switch -qc mv; git mv f.py h.py; git commit -qm mv
git switch -q main; git merge -q --no-ff mv -m "Rename (#3)"$'\n\n'"$DESC"
for variant in whole perfile; do
  git switch -q main; git switch -qc rv-$variant; mkdir -p reviews; printf r > reviews/r.md; git add -A; git commit -qm report
  extra=(); [ $variant = perfile ] && extra=(--finding major=g.py)
  echo "== attest --commit X -a A2 --findings none ${extra[*]}"
  timeout 60 $AIS attest --commit $X -a A2 --findings none "${extra[@]}" --to reviews/r.toml --ai-reviewed-by "GPT Sol 6.2 (OpenAI), reviews/r.md" </dev/null 2>&1 | sed 's/^/    /'
  grep -E '^(commit|path)' reviews/r.toml | sed 's/^/    r.toml: /'
  git add -A; git commit -qm review
  git switch -q main; git merge -q --no-ff rv-$variant -m "Review (#4)"
  levels
  git reset -q --hard HEAD^
done
