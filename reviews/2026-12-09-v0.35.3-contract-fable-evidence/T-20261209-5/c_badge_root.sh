#!/bin/bash
# Where does badge's default --out (badges) go under --root? And guide --skills' default?
AIS=/workspace/python/aisignoff/.venv/bin/aisignoff
W=/tmp/contract-review/T-20261209-5/repos/cwd; rm -rf $W; mkdir -p $W; cd $W
$AIS --root ../history badge
ls -d $W/badges ../history/badges 2>&1
$AIS --root ../guide guide --skills; ls -d $W/.claude ../guide/.claude 2>&1
