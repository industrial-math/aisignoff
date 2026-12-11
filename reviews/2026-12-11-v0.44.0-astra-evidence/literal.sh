#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > a
cat > "$G" <<'END'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
min-ai = "A1"
END
commit initial
git switch -qc pr
echo blue > 'why?.md'
commit add
check
self test || echo "attest=$?"
if test -f reviews/test.toml; then cat reviews/test.toml; commit record; fi
check
