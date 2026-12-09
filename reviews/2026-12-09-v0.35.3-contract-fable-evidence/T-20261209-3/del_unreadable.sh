#!/bin/bash
# 4.4.3: "except deleting a record file that ... can't be read". A landed record file that isn't UTF-8 stops every
# command, but the pull request that deletes it fails the add-only check; an invalid-TOML one (control) may be deleted.
. /tmp/contract-review/T-20261209-3/lib.sh
for kind in badtoml latin1; do
  R=$S/r_delu_$kind; newrepo $R; printf 'one\ntwo\n' > $R/a.txt
  printf '%s' "$HIST_TOML" > $R/SIGNOFF.toml
  commit $R "init

$DECL"
  C1=$(git -C $R rev-parse HEAD); mkdir -p $R/reviews
  if [ $kind = latin1 ]; then
    printf '# caf\xe9\n[[attestations]]\ncommit = "%s"\nAI-Review = "A1"\nAI-Reviewed-by = "M"\nAI-Review-Findings = "none"\n' $C1 > $R/reviews/r.toml
  else
    printf 'garbage =\n' > $R/reviews/r.toml
  fi
  commit $R "record landed past the check"
  echo "== [$kind] on main: every command stops"; run --root $R lint
  git -C $R switch -qc del; git -C $R rm -q reviews/r.toml; git -C $R commit -qm "delete it"
  echo "== [$kind] PR deleting reviews/r.toml"; run --root $R lint --declare-from /dev/null --base main --author Tester
done
