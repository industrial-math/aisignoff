"""The conformance runner under the environment variables that section 8 calls inputs, and whether its cache leg has a cache."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, "/workspace/python/aisignoff/tests/conformance")
import runner
HERE = Path(__file__).parent
cases = {c.stem[:2]: c for c in runner.cases()}
def go(tag, env, picks=("01", "08", "29", "60")):
    old = dict(os.environ); os.environ.update(env)
    try:
        for k in picks:
            for land in runner.variants(cases[k]):
                root = Path(tempfile.mkdtemp(dir=HERE)) / "repo"
                try:
                    problems = runner.run(cases[k], root, land)
                except AssertionError as e:
                    problems = [f"runner stopped: {str(e)[:230]}"]
                cache = sorted(p.name[:14] for p in (root / ".git/aisignoff").glob("*")) if (root / ".git/aisignoff").exists() else []
                print(f"  [{tag}] case {k} [{land}]: {'ok' if not problems else 'FAILS: ' + problems[0][:260]} | cache files after the run: {len(cache)}")
                shutil.rmtree(root.parent, ignore_errors=True)
    finally:
        os.environ.clear(); os.environ.update(old)
go("clean", {})
ev = HERE / "event.json"; ev.write_text(json.dumps({"repository": {"default_branch": "develop"}}))
go("GITHUB_EVENT_PATH names default branch develop (a fork or repository whose default branch isn't main)", {"GITHUB_EVENT_PATH": str(ev)})
go("GITHUB_REF of a merge queue run", {"GITHUB_REF": "refs/heads/gh-readonly-queue/main/pr-1-abc"})
