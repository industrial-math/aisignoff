#!/bin/bash
# inherit = "required" is the fail-closed setting for a 404 that may mean "the token may not read it" (gate.md).
# 0.41 lets a pull request that rewrites the gate file be checked with its own rules exactly in that state.
. /tmp/v042-review/T-20261210-10/lib.sh
# a gh that is signed in but whose token can't read the organisation's .github repository: GitHub answers 404
mkdir -p $W/fakebin; cat > $W/fakebin/gh <<'G'
#!/bin/sh
if [ "$1" = auth ]; then echo tok; exit 0; fi
echo 'gh: Not Found (HTTP 404)' >&2; exit 1
G
chmod +x $W/fakebin/gh; export PATH=$W/fakebin:$PATH
newrepo s1
git remote add origin https://github.com/someorg/somerepo.git
mkdir -p .github; printf 'version = 1\ninherit = "required"\n' > .github/aisignoff-gate.toml
git add -A; git commit -qm $'gate: the organisation rules are required\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane'
echo "== PR 1: an ordinary change, no AI review"
git switch -qc pr1 main; printf 'a\nb\n' > f.py; git commit -qam change
check main 4
echo "== PR 2: the same change, and the gate file set to inherit = false with rules of its own"
git switch -qc pr2 main; printf 'a\nb\n' > f.py
printf 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n' > .github/aisignoff-gate.toml
git commit -qam change
check main 12
