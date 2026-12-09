#!/bin/bash
# Finding: a template quoted as an indented code block (git's usual way to quote in a commit message, and code in
# Markdown) declares: boxes count "after optional indentation", the findings line "after whitespace". Only fenced
# blocks are "text that doesn't count".
cd "$(dirname "$0")"; source lib.sh
cat > f3_msg.txt <<'M'
Ask for the reviewer's model in the template

A filled-in template now looks like this:

    - [x] **G3** AI-autonomous
    - [x] **Claude Opus 6** (Anthropic)
    - [x] **H2** I reviewed every line
    - [x] **A2** A different model checked it. Model and report: GPT-6 (OpenAI), reviews/x.md

    AI-Review-Findings: none
M
echo "== CommonMark rendering of the body:"; tail -n +3 f3_msg.txt > f3_body.md; node render.mjs f3_body.md
echo "== landed (the commit only edits f.txt; without the quote its lines would take the annotation G0 H0 A0)"
new_repo f3_repo; land f3_repo f3_msg.txt; landed_result f3_repo
