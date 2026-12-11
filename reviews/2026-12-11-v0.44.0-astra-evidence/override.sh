#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
cat >> SIGNOFF.toml <<'END'
[[annotations]]
path = "generated.txt"
precedence = "override"
AI-Generation = "G0"
Human-Review = "H0"
Reviewed-by = "Jane"
END
cat > "$G" <<'END'
version = 1
inherit = false
[[model]]
name = "GPT Sol"
version = "6"
tier = 1
[[model]]
name = "Reviewer"
tier = 3
[[develop]]
path = "**"
[[review]]
path = "**"
min-ai = "A1"
[[review]]
path = "generated.txt"
min-ai = "A1"
min-tier = 3
END
echo before > generated.txt
echo one > source
commit init
git switch -qc pr
echo after > generated.txt
commit regen
echo "generated alone"
check
echo two > source
commit source
echo "both"
self one
commit review
check
git switch -q --detach main
git merge -q --no-ff pr -m preview
check HEAD^1
git switch -q pr
git restore --source main generated.txt
commit 'drop regen'
echo "source alone, identical record"
check
