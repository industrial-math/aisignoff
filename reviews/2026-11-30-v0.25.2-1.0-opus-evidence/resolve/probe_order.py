"""Findings order between a line owner's review and attestations recorded BEFORE it (levels.md Findings, history.md
'The later review counts', signoff-toml.md 'Who writes what'). Usage: python probe_order.py /path/to/aisignoff"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import Repo, show  # noqa: E402

TOOL = str(Path(sys.argv[1]).resolve())
A2 = 'AI-Review = "A2"\nAI-Reviewed-by = "GPT Sol (OpenAI), https://x.invalid/r"\n'

# 1. [[commits]] entry restating a commit's AI review (A1, major) recorded AFTER a record-file attestation (A2, none)
r = Repo(TOOL)
try:
    r.write("f.txt", "a\nb\n"); c = r.commit("add", "G0H1")
    r.write("reviews/r.toml", f'[[attestations]]\ncommit = "{c}"\n{A2}AI-Review-Findings = "none"\n')
    r.commit("record A2 none", "none")
    show("1a. after the A2 'none' record", ["G0 H1 A2 F0"] * 2, r.lines("f.txt"))
    r.write("SIGNOFF.toml", (r.root / "SIGNOFF.toml").read_text() +
            f'\n[[commits]]\ncommit = "{c}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "major"\n')
    r.commit("restate: A1 major (recorded later)", "G0H1")
    show("1b. later [[commits]] restatement 'major' counts (newest review), level stays A2",
         ["G0 H1 A2 F2"] * 2, r.lines("f.txt"))
finally:
    r.close()

# 2. an attestation recorded in SIGNOFF.toml before the owner commit, same content: the owner's review is newer
r = Repo(TOOL)
try:
    r.write("f.txt", "a\nb\n"); r.commit("add", "G0H1")
    x = r.git("rev-parse", "HEAD:f.txt")
    r.write("reviews/r.toml", f'[[attestations]]\npath = "f.txt"\nblob = "{x}"\n{A2}AI-Review-Findings = "none"\n')
    r.commit("record A2 none of content X", "none")
    r.write("f.txt", "a\nB\n"); r.commit("edit (content Y)", "G0H1")
    r.write("f.txt", "a\nb\n")
    r.commit("revert to X", "AI-Generation: G1\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Rev One\n"
             "AI-Review: A1\nAI-Reviewed-by: Claude Opus (Anthropic), new session\nAI-Review-Findings: critical")
    # line 2 is owned by 'revert to X', whose review (critical) was recorded after the record file and saw newer content
    show("2. owner's review recorded after an attestation of an older version wins on its lines",
         ["G0 H1 A2 F0", "G1 H1 A2 F3"], r.lines("f.txt"))
finally:
    r.close()
