#!/bin/bash
# attest of the work tree's content records the blob aisignoff computes without the user's clean filter;
# git (with the user's ~/.gitconfig filter, as git lfs install sets one) commits another blob: the attestation covers nothing.
source /tmp/contract-review/T-20261209-1/lib.sh
export HOME=$D/home-ufa; rm -rf $HOME; mkdir -p $HOME; unset XDG_CONFIG_HOME
git config --global filter.upper.clean 'tr a-z A-Z'
R=$D/ufa; newrepo $R
printf '*.dat filter=upper\n' > $R/.gitattributes; printf 'X\n' > $R/g.dat
commit $R init "$MSG3"
cd $R
printf 'x\ny\n' > g.dat     # new content, not committed yet; git will store X Y
$AIS attest -H H3 --reviewed-by Jane g.dat; echo "attest exit $?"
grep -A3 'attestations' SIGNOFF.toml | grep -i blob
echo "git hash-object g.dat (the blob git will commit): $(git hash-object g.dat)"
git add -A; git commit -q -m "edit + attest$MSG1"
sleep 2; touch g.dat
echo "== run A: right after touching g.dat (index stat info stale; aisignoff's git re-reads it without the filter):"; $AIS report --json | summ
git status --porcelain >/dev/null   # the user's git refreshes the index (with the filter): nothing changed
echo "== run B: same commits, same bytes, after the user's 'git status':"; $AIS report --json | summ
C=$D/ufa-clone; rm -rf $C; git clone -q $R $C; cd $C
echo "== run C: a fresh clone of the same commit (as CI has it):"; $AIS report --json | summ
