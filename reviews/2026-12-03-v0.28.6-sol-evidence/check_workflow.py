"""Run the example issue-form workflow with a local Git remote and a stub GitHub API."""
import io
import json
import os
from pathlib import Path
import re
import shlex
import sys
import tempfile
from urllib.error import HTTPError
import urllib.request

sys.dont_write_bytecode = True
from check import CHECKOUT, G0, Repo

WORKFLOWS = CHECKOUT / "examples/workflows"
FORM = """### What should be recorded?

Declare files: how they were made and reviewed (an annotation)

### Files, folders or globs

code.txt

### How much of it did AI write?

G0: nothing, a human wrote it without AI

### How did a human check it?

H1: ran it or reproduced the key results, and read the important parts

### Responsible person

Morgan

### Did an AI review it?

A0: no independent AI review (the checks of the session that wrote it don't count)

### Confirmation

- [x] The answers are true to the best of my knowledge, and I'll review the pull request before it is merged.
"""


def run_embedded_workflow(scratch):
    badges = (WORKFLOWS / "signoff-badges.yml").read_text(encoding="utf-8")
    dispatch = re.search(r"^  workflow_dispatch:([^\n]*)(\n(?: {4}[^\n]*\n)*)", badges, re.M)[0]
    state = scratch / "pr-body.md"

    def fake_urlopen(request):
        path = request.full_url.removeprefix(os.environ["GITHUB_API_URL"])
        data = json.loads(request.data) if request.data else None
        method = request.get_method()
        result = {}
        if "/collaborators/" in path:
            result = {"permission": "write"}
        elif "/contents/" in path:
            raise HTTPError(request.full_url, 404, "Not Found", {}, io.BytesIO(b""))
        elif path.endswith("/dispatches"):
            print(f"Dispatch {data}")
            if data.get("inputs") and "inputs:" not in dispatch:
                print("Stub response: HTTP 422, workflow declares no inputs")
                raise HTTPError(request.full_url, 422, "Unexpected inputs", {}, io.BytesIO(b""))
            print("Stub response: dispatch accepted")
        elif path.endswith("/pulls") and method == "POST":
            state.write_text(data["body"], encoding="utf-8")
            result = {"number": 12, "html_url": "https://example.invalid/example/project/pull/12"}
        elif path.startswith("/repos/example/project/pulls?") or path.endswith("/comments") and method == "GET":
            result = []
        return io.BytesIO(json.dumps(result).encode())

    os.environ.update({
        "GITHUB_EVENT_PATH": str(scratch / "event.json"),
        "GITHUB_REPOSITORY": "example/project",
        "GITHUB_API_URL": "https://example.invalid",
        "GITHUB_TOKEN": "",
        "APP_SLUG": "",
        "DISPATCH_WORKFLOWS": "signoff-badges.yml",
        "SIGNOFF_DRY_RUN": "0",
        "SIGNOFF_REQUEST": "",
        "SIGNOFF_REQUESTER": "",
        "SIGNOFF_REQUESTER_ID": "",
        "SIGNOFF_ASSISTANT": "",
        "PATH": f"{scratch / 'bin'}{os.pathsep}{os.environ['PATH']}",
    })
    urllib.request.urlopen = fake_urlopen
    issue = (WORKFLOWS / "signoff-request.yml").read_text(encoding="utf-8")
    script = issue.split("          python3 - <<'PY'\n", 1)[1].split("\n          PY", 1)[0]
    source = "\n".join(line[10:] for line in script.splitlines())
    exec(compile(source, str(WORKFLOWS / "signoff-request.yml"), "exec"), {"__name__": "__main__"})


def reproduce(scratch):
    repo = Repo(scratch / "work")
    repo.write("code.txt", "a file already on main\n")
    repo.commit("Initial", G0)
    origin = scratch / "origin.git"
    repo.git("clone", "--bare", ".", str(origin))
    repo.git("remote", "add", "origin", str(origin))
    repo.git("fetch", "-q", "origin")
    bindir = scratch / "bin"
    bindir.mkdir()
    wrapper = bindir / "aisignoff"
    wrapper.write_text('#!/bin/sh\nexec uv run --locked aisignoff "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
    (scratch / "event.json").write_text(json.dumps({
        "repository": {"default_branch": "main"},
        "issue": {"number": 12, "body": FORM, "user": {"login": "morgan", "id": 1234}},
    }), encoding="utf-8")

    result = repo.invoke([sys.executable, str(Path(__file__).resolve()), "--embedded", str(scratch)])
    print(f"Example signoff request workflow [exit {result.returncode}]")
    print(result.stdout.strip())
    assert result.returncode == 0, result.stderr
    body = (scratch / "pr-body.md").read_text(encoding="utf-8")
    assert re.search(r"^Human-Review: *$", body, re.M)

    badges = (WORKFLOWS / "signoff-badges.yml").read_text(encoding="utf-8")
    check = re.search(r"^      - name: Check declarations\n        run: (.+)$", badges, re.M)[1]
    command, *args = shlex.split(check)
    assert command == "aisignoff"
    print("Badges workflow's declaration check on the generated branch")
    repo.cli(*args)
    print("Description-aware control on the same branch and body")
    assert repo.cli("lint", "--base", "origin/main", "--declare-from", "-", "--author",
                    "github-actions[bot]", stdin=body).returncode == 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--embedded":
        run_embedded_workflow(Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory(prefix="aisignoff-workflow-", dir="/tmp") as directory:
            reproduce(Path(directory))
