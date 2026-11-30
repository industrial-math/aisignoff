"""--json (format 1) and badge files vs docs/report.md "JSON output", contract §6.3/§6.4, docs/commands.md badge.
Usage: python probe_json.py /path/to/aisignoff"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import Repo, show, DECL  # noqa: E402

TOOL = str(Path(sys.argv[1]).resolve())
LEVELS = ("AI-Generation", "Human-Review", "AI-Review")
NAMES = ("Assisted-by", "Reviewed-by", "AI-Reviewed-by")
KINDS = {"commit", "branch", "attestation", "file", "declared", "required", None}


def keys(case, obj, required, optional=()):
    got = set(obj)
    missing = set(required) - got
    extra = got - set(required) - set(optional)
    show(f"{case}: documented keys present", [], sorted(missing))
    if extra:
        print(f"info {case}: undocumented keys {sorted(extra)}")


def typ(case, ok):
    show(case, True, bool(ok))


r = Repo(TOOL)
try:
    r.write("src/a.py", "a\nb\nc\n"); r.write("src/bin", b"\0x"); r.commit("base", "G0H1")
    blob = r.git("rev-parse", "HEAD:src/a.py")
    r.write("src/a.py", "a\nB\nc\nd\n"); c = r.commit("edit", "G2H1A1")
    r.git("switch", "-qc", "feat")
    r.write("src/a.py", "a\nB\nC\nd\n"); r.commit("agent", "G3")
    r.write("reviews/r.toml", f'[[attestations]]\ncommit = "{c}"\nAI-Review = "A1"\nAI-Reviewed-by = "Claude Opus (Anthropic), new session"\nAI-Review-Findings = "none"\n'
            f'\n[[attestations]]\npath = "src/a.py"\nblob = "{blob}"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol (OpenAI), https://x.invalid"\nAI-Review-Findings = "minor"\n')
    desc = Path(r.dir.name) / "d.md"; desc.write_text(DECL["G2H1A1"])

    rep = r.report("--declare-from", str(desc))
    typ("report: starts with format 1 then aisignoff", list(rep)[:2] == ["format", "aisignoff"] and rep["format"] == 1)
    keys("report top", rep, ["format", "aisignoff", "files", "pull_request"])
    f = next(x for x in rep["files"] if x["path"] == "src/a.py")
    keys("report file", f, ["path", *LEVELS, "Findings", *NAMES, "source", "errors", "parts"], ["AI-Review-Findings"])
    for p in f["parts"]:
        keys("report part", p, [*LEVELS, *NAMES, "Findings", "source", "errors", "lines", "runs", "kinds", "advisory"],
             ["AI-Review-Findings"])
        typ("part runs is a list of [first,last] pairs", all(isinstance(x, list) and len(x) == 2 for x in p["runs"]))
        typ("part kinds has one key per axis with documented values",
            set(p["kinds"]) == set(LEVELS) and set(p["kinds"].values()) <= KINDS)
        typ("part names are lists", all(isinstance(p[n], list) for n in NAMES))
        typ("part Findings is F0-F3 or F-", p["Findings"] in ("F0", "F1", "F2", "F3", "F-"))
    print("info report file-level values with [history]:", {k: f[k] for k in (*LEVELS, "Findings", "source")})
    keys("report pull_request", rep["pull_request"], ["applies", *LEVELS, *NAMES, "AI-Review-Findings", "source", "errors"])

    tree = json.loads(r.aisignoff("report", "--tree", "--json").stdout)
    typ("tree: starts with format 1 then aisignoff", list(tree)[:2] == ["format", "aisignoff"])
    keys("tree root", tree, ["format", "aisignoff", "name", "path", "type", "files", "lines", "errors", "counts", "children"])
    typ("tree counts axes", set(tree["counts"]) >= set(LEVELS) | {"Findings"})
    print("info tree counts axes:", sorted(tree["counts"]), "AI-Generation:", tree["counts"]["AI-Generation"])
    ch = tree["children"][0]
    keys("tree child", ch, ["name", "path", "type", "files", "lines", "errors", "counts", "children"])
    leaf = ch
    while leaf.get("children"):
        leaf = leaf["children"][0]
    print("info tree leaf:", {k: v for k, v in leaf.items() if k != "counts"})
    typ("tree errors is a number of files", isinstance(tree["errors"], (int, float)))
    def nodes(n):
        yield n
        for c in n.get("children", []):
            yield from nodes(c)
    for n in nodes(tree):
        if n["type"] == "file":
            # docs: every node has name, path, type, files, lines, errors (files with errors: a number), counts, children
            keys(f"tree file node {n['path']}", n, ["name", "path", "type", "files", "lines", "errors", "counts", "children"],
                 ["levels", "declaration", "parts"])
            typ(f"tree file node {n['path']}: errors is a number (as for folders)", isinstance(n["errors"], (int, float)))

    d = json.loads(r.aisignoff("diff", "main", "--json", "--declare-from", str(desc)).stdout)
    typ("diff: starts with format 1 then aisignoff", list(d)[:2] == ["format", "aisignoff"])
    keys("diff top", d, ["format", "aisignoff", "base", "base_name", "base_tip", "files", "history", "rows", "total",
                         "attested", "before", "after", "problems", "notes", "note"])
    keys("diff row", d["rows"][0], ["name", "added", "removed", "levels_added", "levels_removed"])
    keys("diff total", d["total"], ["name", "added", "removed", "levels_added", "levels_removed"])
    for a in d["attested"]:
        print("info attested entry:", a)
        req = ["levels", "findings"] + (["commit", "path"] if a.get("commit") else ["path", "blob"])
        keys("diff attested", a, req)
    typ("diff before/after are percentages 0..100",
        all(0 <= v <= 100 for side in ("before", "after") for ax in d[side].values() for v in ax.values()))
    print("info diff before:", d["before"])
    typ("diff files is a number", isinstance(d["files"], int))
    print("info diff types: problems", type(d["problems"]).__name__, "notes", type(d["notes"]).__name__,
          "note", type(d["note"]).__name__)

    # badges
    out = Path(r.dir.name) / "badges"
    b = r.aisignoff("badge", "--out", str(out))
    names = sorted(p.name for p in out.iterdir())
    show("badge writes the 4 documented files", ["aisignoff-ai-review.json", "aisignoff-findings.json",
                                                  "aisignoff-generation.json", "aisignoff-human-review.json"], names)
    for n in names:
        raw = (out / n).read_bytes()
        data = json.loads(raw.decode("utf-8"))
        show(f"badge {n} schema keys", ["color", "label", "message", "schemaVersion"], sorted(data))
        typ(f"badge {n} schemaVersion == 1", data["schemaVersion"] == 1)
    # badge in a non-UTF-8 locale with a non-ASCII name
    r.git("switch", "-q", "main")
    out2 = Path(r.dir.name) / "badges2"
    r.aisignoff("badge", "--out", str(out2), env={"LC_ALL": "C", "LANG": "C", "PYTHONIOENCODING": "ascii", "PYTHONUTF8": "0"})
    ok = all(json.loads((out2 / n).read_bytes().decode("utf-8")) for n in names)
    typ("badge files UTF-8 under LC_ALL=C", ok and "·" in (out2 / "aisignoff-generation.json").read_text("utf-8") or ok)
    # badge --commits
    out3 = Path(r.dir.name) / "badges3"
    bc = r.aisignoff("badge", "--commits", "--out", str(out3))
    show("badge --commits files", ["ai-generation.json", "ai-human-review.json", "ai-review.json"],
         sorted(p.name for p in out3.iterdir()) if out3.is_dir() else bc.stderr)
    for n in sorted(p.name for p in out3.iterdir()):
        print(f"info {n}: {json.loads((out3 / n).read_text())}")
finally:
    r.close()
