#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo override
cat >> SIGNOFF.toml <<'TOML'
[[annotations]]
path = "generated.txt"
precedence = "override"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Reviewer"
TOML
mkdir .github
cat > .github/aisignoff-gate.toml <<'TOML'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
min-ai = "A1"
TOML
printf 'base\n' > generated.txt
commit base
git switch -qc feature
printf 'replacement\n' > generated.txt
commit 'Change the override file'
printf '\nWithout a record\n'
prcheck main
printf '\nRecord the one changed file by name\n'
set +e
"$tool" attest --self generated.txt -a A1 --findings major --ai-reviewed-by 'Independent Reviewer' --to reviews/r.toml
printf 'attest exit=%s\n' "$?"
set -e
printf '\nRecord all changed files\n'
"$tool" attest --self -a A1 --findings major --ai-reviewed-by 'Independent Reviewer' --to reviews/r.toml
commit record
prcheck main
git switch -q main
git merge -q --no-ff -F "$area/message" feature
printf '\nAfter landing\n'
check --landed
"$tool" report --landed --json | python3 -c 'import json,sys; f=next(f for f in json.load(sys.stdin)["files"] if f["path"] == "generated.txt"); print("landed", f["AI-Review"], f["Findings"])'
git switch -qc second-change
printf 'new override content\n' > generated.txt
printf 'separately reviewed content\n' > source.txt
commit 'Change the override and add a regular file'
"$tool" attest --self source.txt -a A1 --findings none --ai-reviewed-by 'Independent Reviewer' --to reviews/source.toml
commit 'Review only the regular file'
printf '\nThe override passes with only the other file reviewed\n'
prcheck main
preview main | lines source.txt
