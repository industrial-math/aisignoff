#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo finding-aliases
printf 'original\n' > old.txt
commit base
printf 'reviewed\n' >> old.txt
commit reviewed
rev=$(git rev-parse HEAD)
git mv old.txt new.txt
commit renamed
record() {
    local output=$1
    shift
    "$tool" attest --commit "$rev" -a A1 --findings none --ai-reviewed-by 'Independent Reviewer' --to "reviews/$output.toml" "$@"
    awk '/^path|^AI-Review-Findings/' "reviews/$output.toml"
}
printf '\nOriginal name first\n'
record original-first --finding major=old.txt --finding minor=new.txt
printf '\nNew name first\n'
record new-first --finding minor=new.txt --finding major=old.txt
