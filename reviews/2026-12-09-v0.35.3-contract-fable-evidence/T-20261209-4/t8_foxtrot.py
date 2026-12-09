"""5.1: "The owner of a line is the commit that git blame --first-parent gives it on the default branch."
9: a repository "doesn't rewrite the history of the default branch".
A "foxtrot" merge: someone commits on an outdated local main and runs 'git pull' (a merge whose FIRST parent is the
local commit, second parent origin's main), then pushes. That is a fast-forward of origin's main, no rewrite, but the
default branch's first-parent chain no longer passes through the pull request merges that landed meanwhile: their
lines get the foxtrot merge as owner."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lib import *

r = Repo("t8")
r.write("SIGNOFF.toml", SIGNOFF)
r.write("f.py", "a\n")
c1 = r.commit(G3H1A0, "init")
local = c1  # someone's local main stays here
# a pull request lands on origin's main: G3, reviewed A2 with a critical finding
r.git("switch", "-q", "-c", "pr")
r.write("f.py", "a\nAI line\n")
r.commit("wip", "wip")
r.git("switch", "-q", "main")
m = r.merge("pr", decl("G3", "H0", "A2", findings="critical"))
r.write("reviews/r.md", "report\n")
r.show("after the pull request (expect line 2: G3 H0 A2 F3)", paths=["f.py"])
# the foxtrot: a local commit on the old main, then 'git pull' merges origin's main into it
r.git("switch", "-q", "-c", "local", c1)
r.write("g.py", "local\n")
r.commit(decl("G0", "H3", "A0"), "local fix")
r.git("merge", "-q", "--no-ff", "-m", "Merge branch 'main' of origin", "main")
fox = r.head()
r.git("switch", "-q", "main")
r.git("merge", "-q", "--ff-only", "local")  # the push: a fast-forward of main
r.show("after the foxtrot merge and push (no history rewritten)", paths=["f.py", "g.py"])
print("  first-parent chain:", r.git("log", "--first-parent", "--format=%h %s").replace("\n", " | "))
