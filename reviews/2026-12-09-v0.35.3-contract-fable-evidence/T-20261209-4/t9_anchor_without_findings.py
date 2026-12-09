"""5.5: "Of the AI reviews of A1-A3 that gave findings and cover a line, the anchor is the one recorded last among
those of the highest level." 4.4.2: "A landed entry without findings counts with its level and leaves the findings of
its lines as they were."
levels.md (Findings, normative): "a review clears a finding only when it is at least as deep as the anchor, the
deepest review of the line"; F0 = "The last review of the line's deepest level, and every review after it, found
nothing".
History: owner A1 'critical'; a landed record A3 WITHOUT findings (committed on main directly, past the gate); then a
record A2 'none'. 5.5 anchors at A2 (the deepest that gave findings) -> F0; levels.md's "the deepest review of the
line" is the A3 -> an A2 review can't clear -> F3."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lib import *

r = Repo("t9")
r.write("SIGNOFF.toml", SIGNOFF)
r.write("f.py", "a\n")
c1 = r.commit(decl("G3", "H1", "A1", by="Claude Opus 6 (Anthropic), new session", findings="critical"), "init")
r.write("reviews/r.md", "report\n")
r.write("reviews/1-deep.toml", record([{"commit": c1, "AI-Review": "A3",
                                         "AI-Reviewed-by": "GPT Sol 6.2 (OpenAI), reviews/r.md"}]))
r.commit(REVIEW_PR, "A3 review without findings, pushed to main")
r.show("owner A1 critical + record A3 without findings", reviewers=True, paths=["f.py"])
r.write("reviews/2-a2.toml", record([{"commit": c1, "AI-Review": "A2",
                                      "AI-Reviewed-by": "GPT Terra 6 (OpenAI), reviews/r.md",
                                      "AI-Review-Findings": "none"}]))
r.commit(REVIEW_PR, "A2 review, none")
r.show("+ later record A2 none (5.5: F0; levels.md 'deepest review of the line' A3: F3)", reviewers=True, paths=["f.py"])
