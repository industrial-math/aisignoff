#!/bin/bash
# The documented way on after a fix (attest --clear, then attest --self, committed together) fails when the
# new record has the same bytes as the first: git sees no change of the record file, so the record's commit
# stays the first round's, and the fix is still "content after the review".
. /tmp/v040-review/T-20261210-3/lib.sh
mkrepo /tmp/v040-review/T-20261210-3/repo-b >/dev/null
git switch -qc pr
printf 'a\nb\nc\nd\n' > f.py; git commit -qam "change"
REV="Claude Sonnet 5 (Anthropic) [effort=high], new session without the generating conversation"
$AIS attest --self -a A1 --findings minor --ai-reviewed-by "$REV" --to reviews/pr.toml | sed 's/^/    attest: /'
git add reviews; git commit -qm "review round 1"
printf 'a\nb\nc\nd fixed\n' > f.py; git commit -qam "fix the finding"
echo "== after the fix (expected to fail)"; preview | head -2
echo "== round 2 as the guide says: attest --clear, attest --self, committed together"
$AIS attest --clear | sed 's/^/    clear: /'
$AIS attest --self -a A1 --findings none --ai-reviewed-by "$REV" --to reviews/pr.toml | sed 's/^/    attest: /'
git add -A reviews; git commit -qm "review round 2" || echo "    (commit: nothing to commit?)"
git log --oneline main..HEAD | sed 's/^/    /'
preview
echo "== same, findings identical too (an A1 that found nothing new):"
mkrepo /tmp/v040-review/T-20261210-3/repo-b2 >/dev/null
git switch -qc pr
printf 'a\nb\nc\nd\n' > f.py; git commit -qam "change"
$AIS attest --self -a A1 --findings none --ai-reviewed-by "$REV" --to reviews/pr.toml >/dev/null
git add reviews; git commit -qm "review round 1"
printf 'a\nb\nc\nd2\n' > f.py; git commit -qam "a later push"
$AIS attest --clear >/dev/null
$AIS attest --self -a A1 --findings none --ai-reviewed-by "$REV" --to reviews/pr.toml >/dev/null
git add -A reviews; git commit -qm "review round 2" 2>&1 | sed 's/^/    commit: /'
git status --short | sed 's/^/    status: /'
preview
