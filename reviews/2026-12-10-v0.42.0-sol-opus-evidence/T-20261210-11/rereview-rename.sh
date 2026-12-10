#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/repro-lib.sh"
printf 'base\n' > old.py
commit base
git switch -qc pr
printf 'changed\n' > old.py
commit change
review() {
    "$AI" attest --self -a A1 --findings none --ai-reviewed-by 'Independent reviewer' --to "reviews/$1.toml"
    commit "Record $1 review"
}
review first
git mv old.py new.py
commit 'Rename file on the branch after review'
review second
printf 'Files named by the two records:\n'
sed -n '/^path =/p' reviews/*.toml
check 'after recording the review again' --declare-from "$DESC" --base main
git rm -q reviews/first.toml
commit 'Remove the old unlanded record'
check 'after explicitly deleting the old record' --declare-from "$DESC" --base main
