#!/bin/bash
# 4.2.3: an unknown key anywhere is exit 2 with a message that says typo or newer aisignoff
. /tmp/contract-review/T-20261209-3/lib.sh
R=$S/r_unknown; newrepo $R; echo x > $R/a.txt
printf '%s' "$HIST_TOML" > $R/SIGNOFF.toml
commit $R "init

$DECL"
H=$(git -C $R rev-parse HEAD)
try() { printf '%s\n%s\n' "$HIST_TOML" "$1" > $R/SIGNOFF.toml; echo "== $2"; run --root $R lint; }
printf 'version = 4\nfoo = 1\n' > $R/SIGNOFF.toml; echo "== top"; run --root $R lint
printf '%s\nfoo = 1\n' "$HIST_TOML" > $R/SIGNOFF.toml; echo "== [history]"; run --root $R lint
try '[review]
foo = 1' "[review]"
printf 'version = 4\n[[annotations]]\npath="**"\nAI-Generation="G0"\nHuman-Review="H1"\nReviewed-by="T"\nfoo=1\n' > $R/SIGNOFF.toml; echo "== annotation"; run --root $R lint
try "[[commits]]
commit = \"$H\"
Human-Review = \"H2\"
Reviewed-by = \"T\"
foo = 1" "[[commits]]"
try "[[attestations]]
commit = \"$H\"
Human-Review = \"H2\"
Reviewed-by = \"T\"
foo = 1" "[[attestations]]"
try '[annotations]
path = "**"' "annotations as a table"
try 'review = 1' "review as a value"
printf '%s' "$HIST_TOML" > $R/SIGNOFF.toml
mkdir -p $R/reviews
printf '[[attestations]]\ncommit = "%s"\nAI-Review = "A1"\nAI-Reviewed-by = "M"\nAI-Review-Findings = "none"\nfoo = 1\n' $H > $R/reviews/r.toml
echo "== record entry"; run --root $R lint
printf 'foo = 1\n[[attestations]]\ncommit = "%s"\nAI-Review = "A1"\nAI-Reviewed-by = "M"\nAI-Review-Findings = "none"\n' $H > $R/reviews/r.toml
echo "== record top"; run --root $R lint
rm $R/reviews/r.toml
mkdir -p $R/.github; printf 'version = 1\nfoo = 1\n' > $R/.github/aisignoff-gate.toml
git -C $R add -A; git -C $R commit -qm "gate

$DECL"
echo "== gate file top key (check before the merge)"
printf '%s\n' "$DECL" > $S/desc.md
git -C $R switch -qc feat; echo y >> $R/a.txt; git -C $R commit -qam wip
run --root $R lint --declare-from $S/desc.md --author Tester --base main
git -C $R switch -q main
printf 'version = 2\n' > $R/.github/aisignoff-gate.toml; git -C $R commit -qam "gate2

$DECL"
git -C $R switch -q feat; git -C $R rebase -q main
echo "== gate file version = 2"
run --root $R lint --declare-from $S/desc.md --author Tester --base main
git -C $R switch -q main
printf 'version = 1.0\n' > $R/.github/aisignoff-gate.toml; git -C $R commit -qam "gate3

$DECL"
git -C $R switch -q feat; git -C $R rebase -q main
echo "== gate file version = 1.0 (float)"
run --root $R lint --declare-from $S/desc.md --author Tester --base main
