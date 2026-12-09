"""A merge queue's GITHUB_REF with --declare-from; a repository whose origin isn't GitHub; diff under the queue ref."""
from mk import *
D = HERE / "desc.md"
r = Repo("q2"); r.write("SIGNOFF.toml", SIGNOFF_H); r.write("src/f.py", "a\nb\n"); r.commit("init" + decl())
r.git("switch", "-q", "-c", "pr"); r.write("src/f.py", "a\nb\nc\n"); r.commit("wip")
Q = {"GITHUB_REF": "refs/heads/gh-readonly-queue/main/pr-7-abc"}
for a in (["lint", "--declare-from", str(D)], ["lint", "--landed", "--declare-from", str(D)], ["report", "--json", "--declare-from", str(D)], ["diff", "main", "--json", "--declare-from", str(D)], ["diff", "main", "--json"]):
    for env in ({}, Q):
        c, o, e = r.ais(*a, env=env); what = (e or o).strip().splitlines()[0][:200] if not o.startswith("{") else ""
        if o.startswith("{"):
            j = json.loads(o); what = ("levels_added " + json.dumps(j["total"]["levels_added"])) if "rows" in j else str([(p["runs"], p["AI-Generation"], p["Human-Review"], p["advisory"]) for f in j["files"] for p in f["parts"]])
        print(f"[exit {c}] {'queue' if env else 'plain'} {' '.join(a[:3])}: {what}")
print("--- origin on a host that isn't GitHub, no gate file (dead proxy, so nothing is contacted)")
dead = {"HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9", "GH_TOKEN": "", "GITHUB_TOKEN": ""}
for url in ("https://forge.invalid/owner/repo.git", "https://github.com/owner-that-is-not-asked/repo.git", None):
    if url: r.git("remote", "add", "origin", url)
    for a in (["lint"], ["lint", "--declare-from", str(D)], ["report", "--json", "--declare-from", str(D)], ["annotate", "src/f.py", "-g", "G0", "-H", "H1", "--reviewed-by", "Jane"]):
        c, o, e = r.ais(*a, env=dead); print(f"[exit {c}] origin={url}: {' '.join(a[:2])}: {(e.strip().splitlines() or ['ok'])[0][:260]}")
    if url: r.git("remote", "remove", "origin"); r.git("checkout", "-q", "--", "SIGNOFF.toml")
