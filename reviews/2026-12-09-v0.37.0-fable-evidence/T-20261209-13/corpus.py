"""What the conformance corpus asserts, read from the case files (no run)."""
import tomllib, re, collections
from pathlib import Path
C = Path("/workspace/python/aisignoff/tests/conformance/cases")
STEP = {"write", "commit", "label", "delete", "move", "binary", "symlink", "branch", "switch", "sync", "land_pr", "preview", "expect", "lint"}
TOP = {"description", "contract", "land", "step", "expect"}
sec = collections.Counter(); n = both = prev = lint1 = lint2 = names = 0; odd = []
nums = []
for f in sorted(C.glob("*.toml")):
    s = tomllib.loads(f.read_text()); n += 1; nums.append(int(f.name[:2]))
    for x in str(s.get("contract", "")).split(): sec[x] += 1
    if set(s) - TOP: odd.append((f.name, "unknown top keys", set(s) - TOP))
    land = s.get("land", ["merge"]); both += land == ["merge", "squash"]
    has_land_pr = any("land_pr" in st for st in s["step"])
    if has_land_pr and len(land) < 2: odd.append((f.name, "lands a pull request, one way only:", land))
    if not has_land_pr and len(land) > 1: odd.append((f.name, "land variants without land_pr", land))
    p = [st for st in s["step"] if "preview" in st]; prev += bool(p)
    for i, st in enumerate(s["step"], 1):
        if set(st) - STEP: odd.append((f.name, f"step {i}: unknown keys", set(st) - STEP))
        if ("expect" in st or "lint" in st) and "preview" not in st: odd.append((f.name, f"step {i}: expect/lint without preview (never checked)", ""))
        if "preview" in st and not st.get("expect"): odd.append((f.name, f"step {i}: preview without expected lines (lint={st.get('lint', 0)})", ""))
    e = s.get("expect", {})
    if not [k for k in e if k not in ("lint", "mode", "reviewers", "reviewed-by")]: odd.append((f.name, "final expect lists no file; lint =", e.get("lint", 0)))
    lint1 += e.get("lint", 0) == 1 or any(st.get("lint") == 1 for st in s["step"]); lint2 += e.get("lint", 0) == 2 or any(st.get("lint") == 2 for st in s["step"])
    names += "reviewers" in e or "reviewed-by" in e
print(f"{n} cases; numbers missing: {sorted(set(range(1, max(nums) + 1)) - set(nums))}; landed both ways: {both}; with a preview step: {prev}; expecting lint 1: {lint1}; lint 2: {lint2}; asserting names: {names}")
print("contract sections named:", dict(sorted(sec.items())))
for o in odd: print("  ", *o)
