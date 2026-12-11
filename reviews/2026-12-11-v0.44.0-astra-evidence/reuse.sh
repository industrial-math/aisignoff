#!/bin/bash
source "$(dirname "$0")/common.sh"
setup(){
newrepo
echo red > a
commit initial
"$A" attest a -H H2 --reviewed-by Pat
"$A" attest a -a A1 --findings major --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to reviews/red.toml
commit reviewed
git mv a b
commit 'red to b'
parts
git switch -qc copy
cp b a
commit 'new copy at old path' "$X"
check main "$X"
parts --declare-from - --base main <<<"$X"
git switch -q main
git merge -q --no-ff copy -m copy -m "$X"
parts
sed -i "/^enabled/a ai-reviews-since = \"$(git rev-parse HEAD)\"" SIGNOFF.toml
commit reset
parts
}
setup
git switch -qc replay
cp reviews/red.toml reviews/replay.toml
commit 'copy good entry exactly per Starting fresh'
check
git switch -q main
git merge -q --no-ff replay -m replay
parts
echo 'control with current name'
setup
git switch -qc current
sed 's/^path = "a"/path = "b"/' reviews/red.toml > reviews/current.toml
cat reviews/current.toml
commit 'record under b'
check
git switch -q main
git merge -q --no-ff current -m current
parts --landed
