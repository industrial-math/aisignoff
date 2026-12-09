"""A 'self' record written for the branch as it was reviewed also covers what is pushed to the branch afterwards,
and a second 'self' record of the same change is ordered by its file name, not by when it was added."""
from lib import *
for land in ("merge", "squash"):
    r = Repo(f"f1-{land}", land); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
    r.branch("pr"); r.write({"f.py": ["a", "reviewed line"]}); r.commit("the change")
    r.write({"reviews/pull1.toml": rec("A3", "none", by="GPT Sol 6.2 (OpenAI), reviews/pull1.md"), "reviews/pull1.md": ["report: read f.py line 2"]})
    r.commit("the review of the change (A3, nothing found)")
    r.show(f"[{land}] before the merge, as reviewed", r.pre(), only=["f.py"])
    r.write({"f.py": ["a", "reviewed line", "pushed after the review", "also after"], "g.py": ["a whole new file, after the review"]})
    r.commit("more work, after the review")
    r.show(f"[{land}] before the merge, after the later push", r.pre(), only=["f.py", "g.py"])
    r.land_pr("pr"); r.show(f"[{land}] landed", only=["f.py", "g.py"])

print("\n=== two rounds of review on one branch: which finding stays is decided by the file names")
for first, second in (("reviews/pull1.toml", "reviews/pull1-rereview.toml"), ("reviews/pull1.toml", "reviews/pull1.rereview.toml"),
                      ("reviews/pull1.toml", "reviews/pull1b.toml")):
    r = Repo("f1-order", "squash"); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
    r.branch("pr"); r.write({"f.py": ["a", "bug"]}); r.commit("the change")
    r.write({first: rec("A2", "critical")}); r.commit("round 1: critical")
    r.write({"f.py": ["a", "fixed"]}); r.commit("fix")
    r.write({second: rec("A2", "none")}); r.commit("round 2: fixed, nothing open")
    r.show(f"round 1 in {first}, round 2 in {second}: before", r.pre(), only=["f.py"])
    r.land_pr("pr"); r.show("landed", only=["f.py"])
print("\n=== and the first round's record can be dropped on the branch (add-only is judged against the base)")
r = Repo("f1-drop", "squash"); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
r.branch("pr"); r.write({"f.py": ["a", "bug"]}); r.commit("the change")
r.write({"reviews/pull1.toml": rec("A3", "critical", by="GPT Sol 6.2 (OpenAI), https://example.org/r")}); r.commit("round 1: A3 critical")
r.git("rm", "-q", "reviews/pull1.toml"); r.write({"reviews/other.toml": rec("A1", "none")}); r.commit("author: drop it, add an A1 none")
r.show("before", r.pre(), only=["f.py"])
