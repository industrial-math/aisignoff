#!/bin/bash
# The organisation's default uses a key or a kind of rule this release doesn't know (as an org would that adopts an
# opt-in rule kind of a later 1.y, contract 6.7). Which repositories can get out by a pull request?
. /tmp/v043-review/T-20261211-1/lib.sh
export PATH=/tmp/v043-review/T-20261211-1/fakebin:$PATH
export ORG_GATE=/tmp/v043-review/T-20261211-1/org-gate.toml
printf 'version = 1\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n' > $ORG_GATE
for variant in no-gate-file own-gate-file; do
  R=/tmp/v043-review/T-20261211-1/r3-$variant; newrepo $R
  git remote set-url origin https://github.com/acme/app.git
  signoff; printf 'a\n' > f.py
  [ $variant = own-gate-file ] && printf 'version = 1\ninherit = true\n' | gatefile
  commit init
  echo "===== $variant: org default fine"
  git switch -q -c pr1; printf 'a\nb\n' > f.py; commit_plain change
  $A lint --declare-from $(desc) --base main >/dev/null 2>&1; echo "plain change: lint exit $?"
  echo "-- org default now uses a rule kind this release doesn't know"
  printf 'version = 1\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n[[future-rule]]\npath = "**"\n' > $ORG_GATE
  $A lint --declare-from $(desc) --base main 2>&1 | head -2; echo "plain change: lint exit ${PIPESTATUS[0]}"
  git switch -q main; git switch -q -c pr2
  printf 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n' | gatefile; commit_plain 'own gate, inherit = false'
  $A lint --declare-from $(desc) --base main 2>&1 | head -3; echo "PR that sets inherit = false: lint exit ${PIPESTATUS[0]}"
  printf 'version = 1\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n' > $ORG_GATE
done
