#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo forms
printf 'base\n' > one.txt
commit base
git switch -qc feature
printf 'new\n' >> one.txt
commit feature
cat > "$area/body" <<'BODY'
- [x] **H1** I ran the tests
AI-Generation: G0
Human-Review: H1
Reviewed-by: Reviewer
BODY
printf 'Landing\n\n' > "$area/message"
cat "$area/body" >> "$area/message"
printf '\nBefore merge: login and Reviewed-by match exactly\n'
check --declare-from "$area/body" --author Reviewer --base main
git switch -qc merge-landing main
git merge -q --no-ff -F "$area/message" feature
printf '\nAfter merge: git author has the same name\n'
check --landed
git switch -qc squash-landing main
git merge -q --squash feature
git commit -qF "$area/message"
printf '\nAfter squash: git author has the same name\n'
check --landed
