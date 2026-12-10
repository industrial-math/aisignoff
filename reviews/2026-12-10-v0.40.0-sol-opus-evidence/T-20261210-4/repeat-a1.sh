#!/usr/bin/env bash
source "$(dirname -- "$0")/repo-lib.sh"
repo repeat-a1
printf 'first\n' > file.txt
commit Base
git switch -qc topic
printf 'first change\n' >> file.txt
commit 'Initial change'
attest_a1
commit 'Record first review'
capture 'Initial check' lint main
printf 'second change\n' >> file.txt
commit 'Follow-up edit'
capture 'Check after follow-up' lint main
"$tool" attest --clear
attest_a1
capture 'Commit second review using the documented invocation' git commit -am 'Record second review'
capture 'Check after recording second review' lint main
"$tool" attest --clear
attest_a1 --to reviews/second-round.toml
commit 'Record second review under a fresh filename'
capture 'Check using a new filename' lint main
