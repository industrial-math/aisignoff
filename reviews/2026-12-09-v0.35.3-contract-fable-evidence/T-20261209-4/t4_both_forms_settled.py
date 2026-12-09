"""4.3: "Key lines and ticked level boxes in one message are an error until a [[commits]] entry settles it."
4.2.6 / 5.1: a [[commits]] entry gives generation and human review only, never an AI review.
Table step 4: "any entry for the commit clears 'ticked boxes next to key lines'".
Which AI review counts once an entry has 'settled' a message whose key lines and boxes give different AI reviews?"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lib import *

BOXES_A3 = """- [x] **G3** AI-autonomous
- [x] **Claude Opus 6** (Anthropic)
- [x] **H1** I ran the tests
- [ ] **A0** No independent AI review
- [ ] **A1** A new AI session. Model, if not one of the above:
- [ ] **A2** A different model. Model and report:
- [x] **A3** A different model, deeper. Model and report: GPT Sol 6.2 (OpenAI), reviews/r.md

AI-Review-Findings: none
"""
KEYS_A1 = """
AI-Generation: G2
Assisted-by: Claude Opus 6 (Anthropic)
Human-Review: H2
Reviewed-by: Jane
AI-Review: A1
AI-Reviewed-by: Claude Opus 6 (Anthropic), new session
"""
for name, msg in (("boxesA3-keysA1", BOXES_A3 + KEYS_A1),
                  ("boxesA0-keysA2", BOXES_A3.replace("[x] **A3**", "[ ] **A3**") + KEYS_A1.replace("A1\nAI-Reviewed-by: Claude Opus 6 (Anthropic), new session", "A2\nAI-Reviewed-by: GPT Sol 6.2 (OpenAI), reviews/r.md"))):
    r = Repo(f"t4-{name}")
    r.write("SIGNOFF.toml", SIGNOFF)
    r.write("reviews/r.md", "report\n")
    r.write("f.py", "a\n")
    c1 = r.commit(msg, "both forms")
    r.show(f"[{name}] message with key lines and ticked boxes", reviewers=True)
    r.write("SIGNOFF.toml", SIGNOFF + f'\n[[commits]]\ncommit = "{c1}"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n')
    r.commit(G0H0A0, "settle it with a [[commits]] entry giving the human review only")
    r.show(f"[{name}] after a [[commits]] entry (H2 only)", reviewers=True, paths=["f.py"])
