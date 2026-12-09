#!/bin/bash
# Builds a repository "the 0.35 way": AI reviews in landed messages (key lines and A boxes), abbreviated hashes
# in SIGNOFF.toml and a record file. Usage: build35.sh DIR
set -eu
R=$1; rm -rf "$R"; mkdir -p "$R"; cd "$R"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=Jane GIT_AUTHOR_EMAIL=jane@example.org GIT_COMMITTER_NAME=Jane GIT_COMMITTER_EMAIL=jane@example.org
T=0; tick(){ T=$((T+1)); export GIT_AUTHOR_DATE="2026-01-01T00:00:$(printf %02d $T)Z"; export GIT_COMMITTER_DATE="$GIT_AUTHOR_DATE"; }
c(){ tick; git add -A; git commit -q -m "$1"; }
git init -q -b main; git config user.name Jane; git config user.email jane@example.org; git config commit.gpgsign false
cat > SIGNOFF.toml <<'T'
version = 4

[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H2"
Reviewed-by = "Jane"

[history]
enabled = true
T
printf 'base1\nbase2\n' > base.py
c $'Start\n\nAI-Generation: G0\nHuman-Review: H2\nReviewed-by: Jane\nAI-Review: A0'
# PR1, squashed: key lines with an A2 review and a major finding
mkdir reviews; printf 'a1\na2\na3\n' > a.py; echo report > reviews/pr1.md
c $'Add a (#1)\n\nAI-Generation: G3\nAssisted-by: Claude Opus 5 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A2\nAI-Reviewed-by: GPT Sol 6.2 (OpenAI), reviews/pr1.md\nAI-Review-Findings: major'
PR1=$(git rev-parse HEAD)
# PR2, squashed: the old template, A1 box ticked
printf 'b1\nb2\n' > b.py
c $'Add b (#2)\n\n- [x] **G2** AI-generated\n- [x] **Claude Opus 5** (Anthropic)\n- [ ] **Other:**\n- [x] **H1** I ran the tests\n- [ ] **A0** No independent AI review\n- [x] **A1** Context-free check\n\nAI-Review-Findings: none'
PR2=$(git rev-parse HEAD)
# a later review of PR1 after its finding was judged fixed: record file, abbreviated hash (0.35 allowed it)
echo report2 > reviews/pr1-again.md
cat > reviews/pr1-again.toml <<T
[[attestations]]
commit = "${PR1:0:10}"
AI-Review = "A2"
AI-Reviewed-by = "GPT Sol 6.2 (OpenAI), reviews/pr1-again.md"
AI-Review-Findings = "none"
T
c $'Review of #1 again (#3)'
printf 'c1\n' > c.py
c $'Quick fix\n\nAI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0'
# a correction with an abbreviated hash
cat >> SIGNOFF.toml <<T

[[commits]]
commit = "${PR2:0:9}"
Human-Review = "H2"
Reviewed-by = "Jane"
T
c $'Correct #2\n\nAI-Generation: G0\nHuman-Review: H2\nReviewed-by: Jane\nAI-Review: A0'
echo "PR1=$PR1 PR2=$PR2"
