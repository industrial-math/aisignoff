#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/repro-lib.sh"
printf 'base\n' > app.py
commit base
git switch -qc pr
printf 'change\n' >> app.py
commit change
git switch -q main
mkdir .github
printf 'not a toml file\n' > .github/aisignoff-gate.toml
commit 'Land unusable gate file by direct commit'
git switch -q pr
printf 'Paths changed by the PR since fork:\n'
git diff --name-only main...pr
check 'PR branch' --declare-from "$DESC" --base main
git switch -qc ci main
git merge -q --no-ff -m 'CI preview' pr
printf 'Paths changed by CI merge against base:\n'
git diff --name-only main HEAD
check 'CI merge preview' --declare-from "$DESC" --base main
git switch -qc repair main
git rm -q .github/aisignoff-gate.toml
commit 'Remove broken repository gate'
check 'PR that deletes the broken gate' --declare-from "$DESC" --base main
git switch -qc broken-replacement main
printf 'still not a toml file\n' > .github/aisignoff-gate.toml
commit 'Replace the malformed gate with another malformed gate'
check 'PR that replaces the broken gate with another broken gate' --declare-from "$DESC" --base main
