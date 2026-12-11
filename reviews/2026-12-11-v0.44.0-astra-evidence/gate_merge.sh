#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo x > f
cat > "$G" <<'END'
version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
min-human = "H0"

[[review]]
path = "docs/**"
min-human = "H1"

[[review]]
path = "**"
min-human = "H0"
END
commit setup
git switch -qc pr
sed -i '13,$d' "$G"
commit 'remove final override'
git switch -q main
sed -i '5,8d' "$G"
commit 'remove redundant default'
git switch -q --detach
git merge -q --no-ff pr -m merge -m "$D"
echo 'merged rules'
cat "$G"
echo 'CI preview'
check HEAD^1
git switch -q main
git merge -q --no-ff pr -m merge -m "$D"
git switch -qc next
echo y >> f
commit next
echo 'next PR'
check
echo 'repair'
git switch -qc repair main
cat >> "$G" <<'RULE'
[[review]]
path = "**"
min-human = "H0"
RULE
commit repair
check
