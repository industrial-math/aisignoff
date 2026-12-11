#!/usr/bin/env bash
source "$(dirname "$0")/repro-lib.sh"
repo gate-delete
git remote add origin https://forge.example.invalid/example/repo.git
mkdir -p .github "$area/bin"
export MOCK_ORG_GATE="$area/org.toml"
cat > "$MOCK_ORG_GATE" <<'TOML'
version = 1
[[develop]]
path = "**"
TOML
cat > "$area/bin/gh" <<'MOCK'
#!/bin/sh
case "$1" in
    auth) printf 'mock-token\n' ;;
    api) cat "$MOCK_ORG_GATE" ;;
    *) exit 99 ;;
esac
MOCK
chmod +x "$area/bin/gh"
export PATH="$area/bin:$PATH"
gate=.github/aisignoff-gate.toml
cat > "$gate" <<'TOML'
version = 1
[[review]]
path = "**"
TOML
cp "$gate" "$area/local.toml"
printf 'base\n' > one.txt
commit 'Working combined gate'
git switch -qc healthy
printf 'healthy\n' >> one.txt
commit 'A change under the combined gate'
printf '\nCombined rules pass a normal change\n'
prcheck main
git switch -qc deletion main
git rm -q "$gate"
commit 'Delete the repo half of the gate'
printf '\nGate deletion itself passes\n'
prcheck main
git switch -q main
git merge -q --no-ff -F "$area/message" deletion
git switch -qc repair
mkdir -p .github
cp "$area/local.toml" "$gate"
commit 'Restore a valid combined gate'
printf '\nThe PR restoring the same valid rules is blocked\n'
prcheck main
git switch -q main
mkdir -p .github
cp "$area/local.toml" "$gate"
commit 'Maintainer restores the catch-all directly'
git switch -qc repaired
printf 'normal\n' >> one.txt
commit 'Normal change after direct repair'
printf '\nAfter direct repair\n'
prcheck main
