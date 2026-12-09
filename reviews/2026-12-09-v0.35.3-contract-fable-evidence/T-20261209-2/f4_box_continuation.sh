#!/bin/bash
# Finding: a box's text "goes on in the lines right below it, up to a blank line, a heading, a list item, a quote,
# a key line or the findings line" (4.3). The code (history._boxes) drops fenced lines before joining, so the first
# prose line after a fenced block becomes part of the box (here: the A2 reviewer); and it ends a box at any line
# starting with '*', '-', '+' or '#' (bold text, '#7', '-->'), which isn't a list item or heading.
cd "$(dirname "$0")"; source lib.sh
fence='```'
cat > f4a_msg.txt <<M
Fix the parser

- [x] **G3** AI-autonomous
- [x] **Claude Opus 6** (Anthropic)
- [x] **H1** I ran the tests
- [x] **A2** A different model checked it. Model and report:
$fence
\$ pytest
$fence
All tests pass.
M
echo "== (a) prose after a fence joins the box above it"; tail -n +3 f4a_msg.txt > f4a.md; node render.mjs f4a.md
new_repo f4a_repo; land f4a_repo f4a_msg.txt; landed_result f4a_repo
cat > f4b_msg.txt <<'M'
Fix the parser

- [x] **G3** AI-autonomous
- [x] **Claude Opus 6** (Anthropic)
- [x] **H1** I ran the tests
- [x] **A2** A different model checked it. Model and report:
**GPT-6** (OpenAI), https://example.org/r.md
M
echo "== (b) a wrapped line starting with bold text ends the box (not a list item)"; tail -n +3 f4b_msg.txt > f4b.md; node render.mjs f4b.md
new_repo f4b_repo; land f4b_repo f4b_msg.txt; landed_result f4b_repo
echo "== (a) before the merge: a prose line with a path after the fence passes the gate's report check"
{ tail -n +3 f4a_msg.txt | sed 's/All tests pass./See reviews\/x.md for the log./'; printf '\nAI-Review-Findings: none\n'; } > f4c_desc.md
new_repo f4c_pr; git -C f4c_pr switch -q -c feature; mkdir -p f4c_pr/reviews; echo x > f4c_pr/reviews/x.md; echo y > f4c_pr/g.txt
git -C f4c_pr add -A; git -C f4c_pr commit -qm change
(cd f4c_pr && $AIS lint --declare-from ../f4c_desc.md --author jane --base main; echo "exit=$?")
