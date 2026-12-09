"""Names on a tie of human reviews.
reviews.md "How reviews combine" 3: "On a tie of levels, the names shown are those of the review recorded last."
reviews.md: "Reviews count in the order they were recorded".
contract table step 7: "on a tie, the names of the last covering [[attestations]] entry of SIGNOFF.toml".
An entry recorded later but written above an older one in SIGNOFF.toml."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lib import *

r = Repo("t6")
r.write("SIGNOFF.toml", SIGNOFF)
r.write("f.py", "a\n")
c1 = r.commit(G3H1A0, "init")
blob = r.blob(c1, "f.py")
old = f'\n[[attestations]]\npath = "f.py"\nblob = "{blob}"\nHuman-Review = "H3"\nReviewed-by = "Old Reviewer"\n'
r.write("SIGNOFF.toml", SIGNOFF + old)
r.commit(G0H0A0, "Old Reviewer attests f.py at H3")
r.show("one attestation", "--json", lint=False)
names = r.lines(key="Reviewed-by")
print("  Reviewed-by:", names["f.py"])
new = f'\n[[attestations]]\npath = "f.py"\nblob = "{blob}"\nHuman-Review = "H3"\nReviewed-by = "New Reviewer"\n'
# the later review is written ABOVE the older entry (by hand, or a tool that keeps entries sorted)
r.write("SIGNOFF.toml", SIGNOFF + new + old)
r.commit(G0H0A0, "New Reviewer attests f.py at H3, entry inserted above")
r.show("New Reviewer recorded last, written first in the file", lint=False)
print("  Reviewed-by:", r.lines(key="Reviewed-by")["f.py"], "(reviews.md: recorded last = New Reviewer)")
