#!/bin/bash
# The "word Model on its own (not Models)" rule (4.3): which spellings name the reviewer.
cd "$(dirname "$0")"; source lib.sh
for box in '**A1** A new session checked it. _Model_: GPT-6 (OpenAI)' \
           '**A1** A new session checked it. MODEL: GPT-6 (OpenAI)' \
           '**A2** Model-based check by GPT-6 (OpenAI). Notes: looked fine' \
           '**A2** A different model checked it. Report: reviews/x.md'; do
  new_repo f8; printf 'x\n\n- [x] **G3** a\n- [x] **Claude Opus 6** (Anthropic)\n- [x] **H1** b\n- [x] %s\n\nAI-Review-Findings: none\n' "$box" > f8_msg.txt
  land f8 f8_msg.txt; echo "######## box: $box"; landed_result f8 | grep -E 'exit=|^f.txt' | sed -E "s/'Assisted-by'.*'AI-Review'/... 'AI-Review'/"
done
