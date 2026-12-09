#!/bin/bash
# Follows docs/migrating.md "To 0.36" and "To 0.37" on the repository of build35.sh and prints each state.
cd /tmp/v037-review/T-20261209-11
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 AISIGNOFF_NO_CACHE=1
NEW=/workspace/python/aisignoff/.venv/bin/aisignoff
./build35.sh $PWD/repo35 >/dev/null; cd repo35
show(){ echo "--- $1"; shift; "$@" lint; echo "lint exit $?"; "$@" report --json | python3 -c '
import json,sys
d=json.load(sys.stdin)
for f in d["files"]:
    for p in f.get("parts",[f]):
        print("  ",f["path"],p.get("runs"),p["AI-Generation"],p["Human-Review"],p["AI-Review"],p["Findings"],p["AI-Reviewed-by"])
print("   problems:",d.get("problems"))'; }
show "0.35.3" ../old35/bin/aisignoff
show "0.36.0 before expanding the hashes" ../old36/bin/aisignoff 2>&1 | head -8
echo "--- To 0.36 step 1 (the documented perl commands)"
perl -i -pe 's{^(\s*(?:commit|require-trailers-since|ai-reviews-since)\s*=\s*")([0-9a-fA-F]{4,39})"}{chomp(my $f = `git rev-parse --verify --quiet $2^{commit}`); $1 . (index($f, lc $2) == 0 ? $f : $2) . "\""}e' SIGNOFF.toml
perl -i -pe 's{^(\s*commit\s*=\s*")([0-9a-fA-F]{4,39})"}{chomp(my $f = `git rev-parse --verify --quiet $2^{commit}`); $1 . (index($f, lc $2) == 0 ? $f : $2) . "\""}e' reviews/*.toml
git diff --stat
git commit -qam $'Expand the hashes\n\nAI-Generation: G0\nHuman-Review: H2\nReviewed-by: Jane\nAI-Review: A0'
show "0.36.0 after" ../old36/bin/aisignoff
show "0.37.0, before the migration" $NEW
echo "--- To 0.37 step 2: migrate-ai-reviews.py --dry-run, then for real, on a branch (a pull request of its own)"
python3 /workspace/python/aisignoff/examples/migrate-ai-reviews.py --dry-run
git switch -qc migrate
python3 /workspace/python/aisignoff/examples/migrate-ai-reviews.py --to reviews/migrated.toml
cat reviews/migrated.toml
git add -A; git commit -qm "Migrate the AI reviews"
echo "--- the check before the merge of the migration pull request (empty description)"
: > /tmp/v037-review/T-20261209-11/empty.md
$NEW lint --declare-from /tmp/v037-review/T-20261209-11/empty.md --author jane --base main; echo "lint exit $?"
git switch -q main; git merge -q --squash migrate; git commit -qm "Migrate the AI reviews (#5)"
show "0.37.0, after the migration landed" $NEW
