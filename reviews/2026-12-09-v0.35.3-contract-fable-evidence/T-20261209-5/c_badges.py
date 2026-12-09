"""Badges: file names, schema, the (self-declared) suffix, in static and history mode, and badge --commits."""
import json, sys
sys.path.insert(0, "/tmp/contract-review/T-20261209-5")
from lib import *
def dump(repo, outdir):
    for f in sorted((repo / outdir).iterdir()):
        raw = f.read_bytes()
        d = json.loads(raw.decode("utf-8"))
        print(f"   {f.name}: keys={sorted(d)} schemaVersion={d.get('schemaVersion')!r} label={d.get('label')!r} message={d.get('message')!r} color={d.get('color')!r}")
for name in ("history", "static"):
    repo = BASE / name
    git(repo, "checkout", "-q", "main")
    show(repo, "badge", "--out", "b1")
    dump(repo, "b1")
    show(repo, "badge", "--commits", "--out", "b2")
    dump(repo, "b2")
# a repository without SIGNOFF.toml, with commits that declare in a template / key lines
r = new_repo("commits_only")
commit(r, "before declarations", {"x": "1\n"})
commit(r, "pr 1\n\nAI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A1\nAI-Reviewed-by: GPT Sol 6.2 (OpenAI), new session\nAI-Review-Findings: none\n", {"y": "2\n"})
commit(r, "pr 2\n\nAI-Generation: G0\n", {"z": "3\n"})
show(r, "badge", "--commits", "--out", "b2", "--markdown")
dump(r, "b2")
show(r, "badge", "--markdown")
