from lib import *
print("=== A: reverting a landed change that carried its review (record + report)")
for land in ("merge", "squash"):
    r = Repo(f"f2-revert-{land}", land); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
    r.branch("pr"); r.write({"f.py": ["a", "b"], "reviews/pull1.toml": rec("A2", "minor", by="GPT Sol 6.2 (OpenAI), reviews/pull1.md"),
                             "reviews/pull1.md": ["report"]}); r.commit("change + review")
    sha = r.land_pr("pr")
    r.branch("revert-1")
    r.git("revert", "--no-edit", *(["-m", "1"] if land == "merge" else []), sha)
    r.show(f"[{land}] the revert as git/GitHub makes it, before the merge", r.pre())
    # keep the report, drop the record
    r.git("checkout", sha, "--", "reviews/pull1.md"); r.commit("keep the report")
    r.show(f"[{land}] revert that keeps the report but deletes the record", r.pre())
    r.git("checkout", sha, "--", "reviews/pull1.toml"); r.commit("keep the record too")
    r.show(f"[{land}] revert that keeps both", r.pre())

print("\n=== B: whitespace-only change with a self record: preview against landed")
for land in ("merge", "squash"):
    r = Repo(f"f2-ws-{land}", land); r.write({"f.py": ["if x:", "  y = 1", "z = 2"]}); r.commit("init\n\n" + D)
    r.branch("pr"); r.write({"f.py": ["if x:", "    y = 1", "z = 3"], "reviews/p.toml": rec("A2", "none")}); r.commit("reindent")
    r.show(f"[{land}] before", r.pre(), only=["f.py"]); r.land_pr("pr"); r.show(f"[{land}] landed", only=["f.py"])

print("\n=== C: a stacked pull request merged into its base: its self record covers the whole base change")
r = Repo("f2-stack", "squash"); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
r.branch("base-pr"); r.write({"big.py": [f"unreviewed {i}" for i in range(5)]}); r.commit("big unreviewed change")
r.branch("stacked"); r.write({"small.py": ["one reviewed line"], "reviews/stacked.toml": rec("A3", "none")}); r.commit("small + its review")
r.switch("base-pr"); r.git("merge", "-q", "--no-ff", "-m", "Merge stacked (#2)", "stacked")
r.show("base-pr before the merge", r.pre(), only=["big.py", "small.py"])

print("\n=== D: commit = \"self\" in SIGNOFF.toml (a person's attestation)")
r = Repo("f2-selfsign"); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
r.branch("pr"); r.write({"f.py": ["a", "b"], "SIGNOFF.toml": SIGNOFF + ["[[attestations]]", 'commit = "self"', 'Human-Review = "H3"', 'Reviewed-by = "Eve"']}); r.commit("x")
r.show("before", r.pre(extra=()), only=["f.py"])

print("\n=== E: override annotation over reviewed lines, then lifted")
r = Repo("f2-override"); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
r.branch("pr"); r.write({"f.py": ["a", "b"], "reviews/p.toml": rec("A3", "critical")}); r.commit("x"); r.land_pr("pr")
r.show("landed", only=["f.py"])
ov = ["[[annotations]]", 'path = "f.py"', 'precedence = "override"', 'AI-Generation = "G0"', 'Human-Review = "H3"', 'Reviewed-by = "Jane"']
r.write({"SIGNOFF.toml": SIGNOFF[:6] + ov + SIGNOFF[6:]}); r.commit("override")
r.show("with the override", only=["f.py"]); print("    gc:", r.cli("gc")[1].strip()[:200])

print("\n=== F: [review] dir = \"\" in history mode")
r = Repo("f2-nodir", signoff=SIGNOFF + ["[review]", 'dir = ""']); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
print("   ", r.cli("attest", "--commit", "HEAD", "-a", "A1", "--findings", "none", "--ai-reviewed-by", "GPT Sol 6.2 (OpenAI), new session")[1].strip())
