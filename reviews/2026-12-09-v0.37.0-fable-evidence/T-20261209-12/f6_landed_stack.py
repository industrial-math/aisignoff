"""The stacked case landed, both ways, and what a later review needs to put the record right."""
from lib import *
for land in ("merge", "squash"):
    r = Repo(f"f6-{land}", land); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
    r.branch("base-pr"); r.write({"big.py": [f"unreviewed {i}" for i in range(3)]}); r.commit("big unreviewed change")
    r.branch("stacked"); r.write({"small.py": ["one reviewed line"], "reviews/stacked.toml": rec("A3", "none")}); r.commit("small + its review")
    r.switch("base-pr"); r.git("merge", "-q", "--no-ff", "-m", "Merge stacked (#2)", "stacked")
    sha = r.land_pr("base-pr"); r.show(f"[{land}] landed", only=["big.py", "small.py"])
    r.branch("later"); r.write({"reviews/later.toml": rec("A1", "critical", commit=sha, path="big.py")}); r.commit("a later A1 review of big.py")
    r.show(f"[{land}] a later A1 review that finds a critical problem in big.py", r.pre(), only=["big.py"])
