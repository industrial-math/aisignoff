"""Exercise the advisory pilot's trusted shell with local fake host/evaluator commands."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


EXAMPLE = Path(__file__).parents[1] / "examples/workflows/signoff-proposal-advisory.yml"


def pilot_script():
    text = EXAMPLE.read_text()
    section = text.split("      - name: Evaluate the current proposal as data\n", 1)[1]
    lines = section.split("        run: |\n", 1)[1].splitlines()
    return "\n".join(line[10:] for line in lines if line.startswith("          ")) + "\n"


def executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace("#!/usr/bin/python3", f"#!{sys.executable}"))
    path.chmod(0o755)


@pytest.mark.skipif(not all(shutil.which(x) for x in ("bash", "jq", "sha256sum")),
                    reason="the advisory GitHub Actions example uses bash, jq and sha256sum")
@pytest.mark.parametrize("mode,expected", [("ok", 0), ("body_changed", 1), ("bad_envelope", 1),
                                           ("missing_body", 1), ("wrong_base", 1), ("two_envelopes", 1),
                                           ("wrong_author", 1), ("bad_comparison", 1),
                                           ("inconsistent_clear", 1), ("inconsistent_changed", 1),
                                           ("valid_incomplete", 0), ("unsafe_incomplete", 1)])
def test_advisory_pilot_checks_inputs_and_does_not_publish_statuses(tmp_path, mode, expected):
    bins = tmp_path / "bin"
    bins.mkdir()
    executable(bins / "gh", '''#!/usr/bin/python3
import json, os, pathlib, sys
args = sys.argv[1:]
if args[:2] == ["auth", "setup-git"]: sys.exit(0)
assert args[0] == "api" and not any(x in args for x in ("POST", "PATCH", "DELETE"))
if "/pulls/" not in args[1]:
    print("main" if "--jq" in args else json.dumps({"default_branch": "main"})); sys.exit(0)
counter = pathlib.Path(os.environ["RUNNER_TEMP"]) / "count"
n = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(n))
body = "changed" if os.environ["MODE"] == "body_changed" and n > 1 else "G0\\n"
result = {"state": "open", "base": {"ref": "main", "sha": "a" * 40,
          "repo": {"full_name": "owner/repo"}}, "head": {"sha": "b" * 40},
          "user": {"login": "Jane"}, "body": body}
if os.environ["MODE"] == "missing_body": del result["body"]
if os.environ["MODE"] == "wrong_base": result["base"]["ref"] = "other"
print(json.dumps(result))
''')
    executable(bins / "git", '''#!/bin/sh
case "$1" in
  fetch|checkout) exit 0 ;;
  rev-parse) case "$2" in *topic) printf '%040d\\n' 0 | tr 0 b ;; *) printf '%040d\\n' 0 | tr 0 a ;; esac ;;
  *) exit 1 ;;
esac
''')
    executable(tmp_path / "aisignoff-evaluator/bin/aisignoff", '''#!/usr/bin/python3
import hashlib, json, os, pathlib, sys
assert sys.argv[1] == "check-pr"
description = pathlib.Path(sys.argv[sys.argv.index("--declare-from") + 1]).read_bytes()
result = {"base": "a" * 40, "topic": "b" * 40, "candidate_commit": "b" * 40,
          "comparison": {"repository": ["github.com", "owner", "repo"], "pr_number": 1},
          "landing_branch": "main", "author": "Jane", "description_sha256": hashlib.sha256(description).hexdigest(),
          "git_host": "github", "candidate": {"status": 0, "output": "ok"},
          "protection": {"status": 1, "output": "changed", "applicable": True,
                         "changes": ["SIGNOFF.toml"], "incomplete": False}}
if os.environ["MODE"] == "bad_envelope": result["protection"]["status"] = True
if os.environ["MODE"] == "bad_comparison": result["protection"]["status"] = 2
if os.environ["MODE"] == "wrong_author": result["author"] = "Other"
if os.environ["MODE"] == "inconsistent_clear": result["protection"]["status"] = 0
if os.environ["MODE"] == "inconsistent_changed": result["protection"]["changes"] = []
if os.environ["MODE"] in ("valid_incomplete", "unsafe_incomplete"):
    result["protection"]["incomplete"] = True
    result["candidate"]["status"] = 2 if os.environ["MODE"] == "valid_incomplete" else 0
print(json.dumps(result))
if os.environ["MODE"] == "two_envelopes": print(json.dumps(result))
sys.exit(result["candidate"]["status"])
''')
    summary = tmp_path / "summary"
    env = {**os.environ, "PATH": str(bins) + os.pathsep + os.environ["PATH"],
           "RUNNER_TEMP": str(tmp_path), "GITHUB_REPOSITORY": "owner/repo", "PR": "1",
           "GITHUB_STEP_SUMMARY": str(summary), "MODE": mode}
    result = subprocess.run(["bash", "-c", pilot_script()], env=env, cwd=tmp_path,
                            capture_output=True, text=True)
    assert (result.returncode == 0) == (expected == 0), result.stderr
    if expected == 0:
        assert "not a required Candidate or Protection status" in summary.read_text()
    else:
        assert not summary.exists() or not summary.read_text()
