#!/bin/bash
# min-ai with per-file self entries: a review of one file of the change doesn't meet min-ai for another file.
. /tmp/v042-review/T-20261210-10/lib.sh
newrepo s5
mkdir -p .github; printf 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n[[review]]\npath = "f.py"\nmin-ai = "A2"\n' > .github/aisignoff-gate.toml
git add -A; git commit -qm $'gate\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane'
git switch -qc pr; printf 'a\nb\n' > f.py; printf 'x\ny\n' > g.py; git commit -qam change
review g.py
check main 6
