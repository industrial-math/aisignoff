#!/bin/bash
# After upgrade.sh: is the "landed commits name an AI review" message a note or a warning, does it go away after
# the migration, and what does a second run of the migration script do?
cd /tmp/v037-review/T-20261209-11
./upgrade.sh >/dev/null 2>&1; cd repo35
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 AISIGNOFF_NO_CACHE=1
NEW=/workspace/python/aisignoff/.venv/bin/aisignoff
echo "--- lint --strict after the migration landed"; $NEW lint --strict | head -3; echo "exit ${PIPESTATUS[0]}"
echo "--- the script again (as the note still asks)"
python3 /workspace/python/aisignoff/examples/migrate-ai-reviews.py --to reviews/migrated-again.toml | tail -3
git add -A; git commit -qm "Migrate again (#6)"
$NEW lint | tail -2; echo "exit $?"
$NEW report --files
