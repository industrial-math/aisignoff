"""Check the --json outputs in out/ against 6.3 and docs/report.md 'JSON output'."""
import json, glob, os
LEVEL_KEYS = ["AI-Generation", "Human-Review", "AI-Review"]
NAME_KEYS = ["Assisted-by", "Reviewed-by", "AI-Reviewed-by"]
DOC_FILE = set(["path", *LEVEL_KEYS, "Findings", "AI-Review-Findings", *NAME_KEYS, "source", "errors", "parts"])
DOC_PART = set([*LEVEL_KEYS, *NAME_KEYS, "Findings", "AI-Review-Findings", "source", "errors", "lines", "runs", "kinds", "advisory"])
DOC_TOP_REPORT = {"format", "aisignoff", "mode", "files", "problems", "pull_request"}
DOC_PR = {"applies", *LEVEL_KEYS, *NAME_KEYS, "AI-Review-Findings", "source", "errors"}
DOC_DIR = {"name", "path", "type", "files", "lines", "errors", "counts", "children"}
DOC_FILENODE = {"name", "path", "type", "files", "lines", "levels", "declaration", "errors", "counts", "parts"}
DOC_TREEPART = {"lines", "runs", "declaration", "levels", "errors", "advisory"}
DOC_DIFF = {"format", "aisignoff", "mode", "base", "base_name", "base_tip", "files", "history", "rows", "total", "attested", "before", "after", "problems", "notes", "note"}
def chk_runs(where, part):
    runs = part["runs"]
    n = sum(b - a + 1 for a, b in runs)
    if any(a > b for a, b in runs) or runs != sorted(runs) or any(r[0] < 1 for r in runs):
        print(f"  RUNS not ascending/1-based at {where}: {runs}")
    if n != part["lines"]:
        print(f"  RUNS lines {n} != lines {part['lines']} at {where}")
for f in sorted(glob.glob("out/*.json")):
    tag = os.path.basename(f)[:-5]
    d = json.load(open(f))
    print(f"== {tag}: format={d.get('format')} aisignoff={d.get('aisignoff')} mode={d.get('mode')}")
    if "diff" in tag:
        extra = set(d) - DOC_DIFF; miss = DOC_DIFF - set(d)
        if extra or miss: print(f"  top extra={extra} missing={miss}")
        print(f"  note={d['note']!r} notes={d['notes']} problems={d['problems']}")
        for row in d["rows"] + [d["total"]]:
            for side in ("added", "removed"):
                for axis, c in row[f"levels_{side}"].items():
                    if sum(c.values()) != row[side]:
                        print(f"  COUNT {row['name']} {side} {axis}: {c} sum {sum(c.values())} != {row[side]}")
        for side in ("before", "after"):
            for axis, c in d[side].items():
                if abs(sum(c.values()) - 100) > 1e-6: print(f"  {side} {axis} sums to {sum(c.values())}")
        if d["attested"]: print("  attested:", d["attested"])
        continue
    if "tree" in tag:
        extra = set(d) - DOC_DIR - {"format", "aisignoff", "mode", "problems", "pull_request"}
        if extra: print(f"  root extra {extra}")
        if "pull_request" in d: print("  pull_request:", {k: d['pull_request'][k] for k in ('applies', 'AI-Generation', 'AI-Review-Findings', 'errors')})
        def walk(n, depth=0):
            if n["type"] == "dir":
                ex = set(n) - DOC_DIR - ({"format", "aisignoff", "mode", "problems", "pull_request"} if depth == 0 else set())
                ms = DOC_DIR - set(n)
                if ex or ms: print(f"  dir {n['path']!r} extra={ex} missing={ms}")
                names = [c["name"] for c in n["children"]]
                for axis, c in n["counts"].items():
                    if abs(sum(c["files"].values()) - n["files"]) > 1e-9: print(f"  COUNT files {n['path']} {axis} {c['files']} != {n['files']}")
                    if sum(c["lines"].values()) != n["lines"]: print(f"  COUNT lines {n['path']} {axis} {c['lines']} != {n['lines']}")
                for c in n["children"]: walk(c, depth + 1)
            else:
                ex = set(n) - DOC_FILENODE; ms = {"name", "path", "type", "files", "lines", "levels", "declaration", "errors"} - set(n)
                if ex or ms: print(f"  file {n['path']} extra={ex} missing={ms}")
                if "counts" in n and len(n.get("parts", [])) <= 1: print(f"  file {n['path']} has counts with {len(n.get('parts', []))} part(s)")
                if d["mode"] == "history" and "parts" not in n: print(f"  file {n['path']} no parts in history")
                for p in n.get("parts", []):
                    ex = set(p) - DOC_TREEPART
                    if ex: print(f"  treepart {n['path']} extra {ex}")
                    chk_runs(n["path"], p)
                for k in LEVEL_KEYS:
                    if n["declaration"].get(k) is None and n["levels"].get(k) != "undeclared":
                        print(f"  file {n['path']} declaration {k}=None but levels {n['levels'].get(k)}")
        walk(d)
        continue
    extra = set(d) - DOC_TOP_REPORT
    if extra: print(f"  top extra {extra}")
    paths = [x["path"] for x in d["files"]]
    if paths != sorted(paths): print(f"  FILES NOT SORTED: {paths}")
    if "pull_request" in d:
        pr = d["pull_request"]
        print("  pull_request:", {k: pr.get(k) for k in ('applies', 'AI-Generation', 'AI-Review', 'AI-Review-Findings', 'source', 'errors')})
        if set(pr) ^ DOC_PR: print("  pr keys diff", set(pr) ^ DOC_PR)
    for x in d["files"]:
        ex = set(x) - DOC_FILE
        if ex: print(f"  file {x['path']} extra {ex}")
        for k in ["path", *LEVEL_KEYS, "Findings", *NAME_KEYS, "source", "errors"]:
            if k not in x: print(f"  file {x['path']} MISSING {k}")
        if d["mode"] == "history" and "parts" not in x: print(f"  file {x['path']} no parts")
        if d["mode"] == "static" and "parts" in x: print(f"  file {x['path']} parts in static")
        for p in x.get("parts", []):
            ex = set(p) - DOC_PART
            if ex: print(f"  part {x['path']} extra {ex}")
            for k in DOC_PART - {"AI-Review-Findings"}:
                if k not in p: print(f"  part {x['path']} MISSING {k}")
            chk_runs(x["path"], p)
        print(f"  {x['path']:20} " + " ".join(str(x.get(k)) for k in LEVEL_KEYS) + f" F={x['Findings']} ARF={x.get('AI-Review-Findings', '-')} err={len(x['errors'])} parts={[(p['lines'], p['runs'], [p[k] for k in LEVEL_KEYS], p['Findings'], p['kinds'], p['advisory']) for p in x.get('parts', [])]}")
