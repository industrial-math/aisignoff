"""How the tests run the check of a pull request (aisignoff check-pr), as one call."""
import json
import os
import subprocess
import sys


def proposal_result(repo, description, *options, base="main", author="Dev", preview=None, env=None) -> dict:
    """The JSON of check-pr for the proposal at HEAD of REPO (a Repo of the tests, or a folder): DESCRIPTION is a file.
    PREVIEW: HEAD is a merge preview of this topic. The exit code must be Candidate's status."""
    root = str(getattr(repo, "d", repo))
    topic = ["--topic", preview, "--preview-topic", preview] if preview else ["--topic", subprocess.run(
        ["git", "-C", root, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()]
    args = ["check-pr", "--base", base, *topic, "--declare-from", str(description), *options]
    r = subprocess.run([sys.executable, "-m", "aisignoff", *args, *(["--author", author] if author else [])], cwd=root,
                       capture_output=True, text=True, env=env or dict(os.environ))
    assert r.stdout, r.stderr
    result = json.loads(r.stdout)
    assert r.returncode == result["candidate"]["status"], r.stdout
    return result


def check_pr(repo, description, *options, **given) -> tuple[int, str]:
    """(status, output) of the Candidate result."""
    candidate = proposal_result(repo, description, *options, **given)["candidate"]
    return candidate["status"], candidate["output"]


def protected(repo, description, *options, **given) -> tuple[int, int, list[str]]:
    """(Candidate's status, Protection's status, the protected paths the change alters)."""
    result = proposal_result(repo, description, *options, **given)
    return result["candidate"]["status"], result["protection"]["status"], result["protection"].get("changes", [])


def pr_report(repo, description, *options, **given) -> dict:
    """Candidate's report: the levels the change would land with ("files", as report --json) and "pull_request"."""
    candidate = proposal_result(repo, description, *options, **given)["candidate"]
    assert "report" in candidate, candidate["output"]
    return candidate["report"]
