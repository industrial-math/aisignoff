#!/bin/bash
# 2.2 "doesn't depend on ... the locale": with a filesystem encoding that isn't UTF-8 (here PYTHONUTF8=0 LC_ALL=C;
# on Python 3.11-3.14 any non-UTF-8 locale such as de_DE.ISO-8859-1 does the same without PYTHONUTF8), lint
# silently leaves out every file whose name isn't ASCII, and passes a repository it must fail.
source /tmp/contract-review/T-20261209-1/lib.sh
R=$D/locdrop; rm -rf $R; mkdir -p $R; git -C $R init -q -b main
git -C $R config user.name T; git -C $R config user.email t@e; git -C $R config commit.gpgsign false
printf 'version = 4\n[[annotations]]\npath = "*.py"\nAI-Generation = "G0"\nHuman-Review = "H0"\nReviewed-by = "Jane"\n[history]\nenabled = true\nundeclared = "error"\n' > $R/SIGNOFF.toml
printf 'print(1)\n' > $R/ok.py
commit $R init "$MSG3"
printf 'undeclared\n' > "$R/café.txt"
commit $R "add café.txt, declaring nothing" ""
cd $R
echo "== lint (default environment)"; $AIS lint; echo "exit $?"
echo "== PYTHONUTF8=0 LC_ALL=C lint"; PYTHONUTF8=0 LC_ALL=C $AIS lint; echo "exit $?"
echo "== badge, default vs PYTHONUTF8=0 LC_ALL=C"; $AIS badge --out $D/ld-b1 >/dev/null; PYTHONUTF8=0 LC_ALL=C $AIS badge --out $D/ld-b2 >/dev/null; cat $D/ld-b1/aisignoff-generation.json; echo; cat $D/ld-b2/aisignoff-generation.json; echo
