#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > a
commit initial
git switch -qc pr
echo blue > a
commit add
self test
commit record
check
git switch -q main
git merge -q --no-ff pr -m reviewed -m "$D"
both(){
 parts
 "$A" badge --commits --out .git/badges
 cat .git/badges/ai-review.json; echo
}
both
git mv reviews audits
printf '\n[review]\ndir = "audits"\n' >> SIGNOFF.toml
commit move
both
