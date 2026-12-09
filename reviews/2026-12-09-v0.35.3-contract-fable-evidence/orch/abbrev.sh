#!/bin/bash
# An abbreviated commit hash in a record file, and a second commit object with the same 7 digits.
set -u
A=/workspace/python/aisignoff/.venv/bin/aisignoff
R=/tmp/contract-review/orch/abbrev; rm -rf "$R"; mkdir -p "$R"; cd "$R"
git init -q -b main .; git config user.name t; git config user.email t@example.org; git config commit.gpgsign false
printf 'version = 4\n[history]\nenabled = true\nundeclared = "error"\n' > SIGNOFF.toml
D=$'AI-Generation: G3\nAssisted-by: Claude Opus 5 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0'
printf 'one\ntwo\n' > code.txt; git add -A; git commit -q -m "first" -m "$D"
C=$(git rev-parse HEAD); echo "commit $C"
mkdir reviews; printf 'report\n' > reviews/r.md
printf '[[attestations]]\ncommit = "%s"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol 6 (OpenAI), reviews/r.md"\nAI-Review-Findings = "major"\n' "${C:0:7}" > reviews/r.toml
git add -A; git commit -q -m "review"
echo "--- before: lint"; $A lint; echo "exit $?"
$A report --json | python3 -c "import json,sys; d=json.load(sys.stdin); [print(f['path'], [(p.get('AI-Review'), p.get('findings')) for p in f.get('parts',[f])]) for f in d['files'] if f['path']=='code.txt']"
if [ ! -f ../collision-$C.txt ]; then (cd .. && python3 collide.py "${C:0:7}" "$(git -C "$R" rev-parse 'HEAD^{tree}')" && mv collision.txt "collision-$C.txt"); fi
X=$(git hash-object -t commit -w ../collision-$C.txt); echo "second commit object (on no branch): $X"
echo "--- after: lint"; $A lint; echo "exit $?"
$A report --json | python3 -c "import json,sys; d=json.load(sys.stdin); [print(f['path'], [(p.get('AI-Review'), p.get('findings')) for p in f.get('parts',[f])]) for f in d['files'] if f['path']=='code.txt']; print(d.get('problems'))"
echo "--- a pull request that writes the full hash into the record file"
git switch -q -c fix; sed -i "s/${C:0:7}/$C/" reviews/r.toml; git commit -q -am "full hash"
printf 'no declaration: a review\n' > ../desc.md
$A lint --declare-from ../desc.md --author t --base main; echo "exit $?"
echo "--- a pull request that deletes the record file"
git switch -q main; git switch -q -c del; git rm -q reviews/r.toml; git commit -q -m "delete the record"
$A lint --declare-from ../desc.md --author t --base main; echo "exit $?"
