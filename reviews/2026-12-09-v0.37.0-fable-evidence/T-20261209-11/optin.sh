#!/bin/bash
# requires-aisignoff (contract 4.2.3), format versions, and the mode switch (4.5.3).
. /tmp/v037-review/T-20261209-11/lib.sh
HEADN=3
for req in '"1.2"' '"0.99"' '"0.37"' '"0.37.1"' '"0.22"' '"1"' '"2.0"' '">=1.2"' '"1.2.0rc1"' '"v1.2"' '1.2' '""' '"0.37.0.1"' '"01.2"'; do
  new o1 "requires-aisignoff = $req
new-key = 1"
  echo "requires-aisignoff = $req  + unknown key"; $A lint 2>&1 | head -2 | cut -c1-330; echo "  -> exit ${PIPESTATUS[0]}"
done
echo "=== requires-aisignoff newer, no unknown key"
new o2 'requires-aisignoff = "1.2"'; run lint
echo "=== a record file with an unknown key, SIGNOFF.toml requires 1.2"
new o3 'requires-aisignoff = "1.2"'; printf 'version = 1\nwithdraws = "x"\n' > reviews/r.toml; run lint
echo "=== a record file with version = 2 (no requires-aisignoff)"
new o4; printf 'version = 2\n' > reviews/r.toml; run lint
echo "=== SIGNOFF.toml version 5, version 3"
new o5; sed -i 's/version = 4/version = 5/' SIGNOFF.toml; run lint; sed -i 's/version = 5/version = 3/' SIGNOFF.toml; run lint
echo "=== a pull request that raises requires-aisignoff and uses a key of that release: what the older release says before the merge"
new o6; git switch -qc pr; sed -i 's/version = 4/version = 4\nrequires-aisignoff = "1.2"\nnew-key = 1/' SIGNOFF.toml; c "Opt in"
run lint --declare-from $S/decl.md --author jane --base main
echo "=== a pull request that only adds requires-aisignoff = 0.37 (is it a protected setting?)"
new o7; git switch -qc pr; sed -i 's/version = 4/version = 4\nrequires-aisignoff = "0.37"/' SIGNOFF.toml; c "Pin"
run lint --declare-from $S/decl.md --author jane --base main
