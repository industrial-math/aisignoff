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
END
commit initial
git switch -qc pr
sed -i 's/version = 1/version = 2/' "$G"
commit format
check
git switch -q main
git merge -q --no-ff pr -m format -m "$D"
git switch -qc other
echo blue >> a
commit other
check
