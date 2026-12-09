"""Two rounds of review of one change, recorded with the tool's own command and its default file names."""
from lib import *
A = ("attest", "--self", "-a", "A2", "--ai-reviewed-by", "GPT Sol 6.2 (OpenAI), https://example.org/report")
for land in ("merge", "squash"):
    r = Repo(f"f4-{land}", land); r.write({"f.py": ["a"]}); r.commit("init\n\n" + D)
    r.branch("fix-solver"); r.write({"f.py": ["a", "bug"]}); r.commit("the change")
    print("   ", r.cli(*A, "--findings", "critical")[1].strip().splitlines()[0][:200]); r.commit("round 1: the reviewer finds a critical problem")
    r.write({"f.py": ["a", "fixed"]}); r.commit("the author fixes it")
    print("   ", r.cli(*A, "--findings", "none")[1].strip().splitlines()[0][:200]); r.commit("round 2: the reviewer finds it fixed")
    print("    record files:", sorted(p.name for p in (r.root / "reviews").glob("*.toml")))
    r.show(f"[{land}] before the merge", r.pre(), only=["f.py"]); r.land_pr("fix-solver"); r.show(f"[{land}] landed", only=["f.py"])
