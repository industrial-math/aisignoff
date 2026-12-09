#!/bin/bash
# 6.2: an invalid SIGNOFF.toml is exit 2 "with a message and no traceback"; a NUL (\u0000) in a string gives exit 3
. /tmp/contract-review/T-20261209-3/lib.sh
R=$S/r_nul; newrepo $R; printf 'one\n' > $R/a.txt
printf '%s' "$HIST_TOML" > $R/SIGNOFF.toml
commit $R "init

$DECL"
for extra in 'default-branch = "ma\u0000in"' 'ignore-revs-file = "x\u0000y"'; do
  printf 'version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "T"\n[history]\n%s\n' "$extra" > $R/SIGNOFF.toml
  echo "== [history] $extra"; run --root $R lint | grep -E "ValueError|internal error|exit"
done
printf '%s\n[[attestations]]\npath = "a\\u0000.txt"\nblob = "%s"\nHuman-Review = "H2"\nReviewed-by = "T"\n' "$HIST_TOML" $(git -C $R rev-parse HEAD:a.txt) > $R/SIGNOFF.toml
echo '== [[attestations]] path = "a\u0000.txt"'; run --root $R lint | grep -E "ValueError|internal error|exit"
