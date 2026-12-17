"""Check that the optional workflow separates and preserves both verdicts."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


EXAMPLE = Path(__file__).parents[1] / "examples/workflows/signoff-proposal.yml"


def executable(path, text):
    path.write_text(text.replace("#!/usr/bin/python3", f"#!{sys.executable}"))
    path.chmod(0o755)


@pytest.mark.skipif(not all(shutil.which(x) for x in ("bash", "jq")), reason="workflow uses bash and jq")
@pytest.mark.parametrize("candidate,protection", [(0, 0), (0, 1), (1, 0), (2, 1), (1, 2), (0, None)])
def test_workflow_emits_both_verdicts_even_when_candidate_fails(tmp_path, candidate, protection):
    text = EXAMPLE.read_text()
    block = text.split("      - name: Evaluate the proposal\n", 1)[1].split("        run: |\n", 1)[1]
    script = "\n".join(line[10:] for line in block.splitlines() if line.startswith("          ")) + "\n"
    bins = tmp_path / "bin"
    bins.mkdir()
    executable(bins / "gh", "#!/bin/sh\nexit 0\n")
    executable(bins / "git", '''#!/bin/sh
case "$1" in
  fetch) exit 0 ;;
  rev-parse) case "$2" in *topic|HEAD) printf '%040d\\n' 0 | tr 0 b ;; *) printf '%040d\\n' 0 | tr 0 a ;; esac ;;
  *) exit 1 ;;
esac
''')
    executable(bins / "aisignoff", '''#!/usr/bin/python3
import json, os, sys
c = int(os.environ["CANDIDATE"])
if os.environ["PROTECTION"] == "None":
    print("{}")
    sys.exit(0)
p = int(os.environ["PROTECTION"])
print(json.dumps({"candidate": {"status": c}, "protection": {"status": p}}))
sys.exit(c)
''')
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"ref": "main", "sha": "a" * 40},
                                                  "head": {"sha": "b" * 40}, "number": 1,
                                                  "user": {"login": "Jane"}, "body": "declaration"}}))
    output = tmp_path / "output"
    env = {**os.environ, "PATH": str(bins) + os.pathsep + os.environ["PATH"],
           "GITHUB_EVENT_PATH": str(event), "RUNNER_TEMP": str(tmp_path), "GITHUB_OUTPUT": str(output),
           "CANDIDATE": str(candidate), "PROTECTION": str(protection)}
    result = subprocess.run(["bash", "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True)
    if protection is None:
        assert result.returncode != 0
        assert not output.exists() or not output.read_text()
    else:
        assert result.returncode == 0, result.stderr
        assert output.read_text().splitlines() == [f"candidate={candidate}", f"protection={protection}"]
    assert text.count("if: always()") == 2
    assert 'test "$EVALUATION" = success && test "$RESULT" = 0' in text


@pytest.mark.parametrize("strict,expected", [(False, ["candidate=0", "protection=1"]),
                                             (True, ["candidate=1", "protection=1"])])
def test_workflow_with_real_git_and_cli(tmp_path, monkeypatch, strict, expected):
    """Fetch local host refs and preserve the verdicts emitted by the actual CLI."""
    from test_review_018 import DECL
    from test_split_checks import CONFIG, GATE, HIST, STRICT, proposal

    if not all(shutil.which(x) for x in ("bash", "jq", "git")):
        pytest.skip("workflow uses bash, jq and git")
    r = proposal(tmp_path, monkeypatch, **({GATE: STRICT} if strict else {}))
    base = r.g("rev-parse", "main")
    r.write(CONFIG, [HIST, "# protected change"])
    if strict:
        r.write("f.py", ["changed"])
    topic = r.commit("change policy\n\n" + DECL)
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(origin)], check=True)
    r.g("remote", "add", "origin", str(origin))
    r.g("push", "-q", "origin", "main:refs/heads/main", "topic:refs/pull/1/head")
    bins = tmp_path / "bin"
    bins.mkdir()
    executable(bins / "gh", "#!/bin/sh\nexit 0\n")
    import shlex
    executable(bins / "aisignoff", f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -m aisignoff \"$@\"\n")
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"ref": "main", "sha": base},
                                                   "head": {"sha": topic}, "number": 1,
                                                   "user": {"login": "Dev"}, "body": DECL}}))
    output = tmp_path / "output"
    env = {**os.environ, "PATH": str(bins) + os.pathsep + os.environ["PATH"],
           "PYTHONPATH": str(Path(__file__).parents[1] / "src"),
           "GITHUB_EVENT_PATH": str(event), "RUNNER_TEMP": str(tmp_path), "GITHUB_OUTPUT": str(output)}
    text = EXAMPLE.read_text()
    block = text.split("      - name: Evaluate the proposal\n", 1)[1].split("        run: |\n", 1)[1]
    script = "\n".join(line[10:] for line in block.splitlines() if line.startswith("          ")) + "\n"
    result = subprocess.run(["bash", "-c", script], cwd=r.d, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert output.read_text().splitlines() == expected


@pytest.mark.skipif(not all(shutil.which(x) for x in ("bash", "jq")), reason="workflow uses bash and jq")
@pytest.mark.parametrize("name", ["signoff-lint.yml", "signoff-badges.yml"])
def test_the_lint_workflows_check_the_pull_request_too(tmp_path, monkeypatch, name):
    """On the merge preview: Candidate's status is the step's, and a protected change is only a notice."""
    import shlex
    from test_review_018 import DECL
    from test_split_checks import CONFIG, HIST, proposal

    r = proposal(tmp_path, monkeypatch)
    r.write(CONFIG, [HIST, "# protected change"])
    topic = r.commit("change policy")
    r.g("switch", "-q", "--detach", "main")
    r.g("merge", "-q", "--no-ff", "-m", "preview", "topic")
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(origin)], check=True)
    r.g("remote", "add", "origin", str(origin))
    r.g("push", "-q", "origin", "main:refs/heads/main", "topic:refs/pull/1/head")
    bins = tmp_path / "bin"
    bins.mkdir()
    pull = tmp_path / "pull.json"
    executable(bins / "gh", f"#!/bin/sh\ncat {shlex.quote(str(pull))}\n")
    executable(bins / "aisignoff", f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -m aisignoff \"$@\"\n")
    text = (EXAMPLE.parent / name).read_text()
    block = text.split("      - name: Check the pull request's declaration\n", 1)[1].split("        run: |\n", 1)[1]
    script = "\n".join(line[10:] for line in block.split("\n      - ", 1)[0].splitlines()) + "\n"
    env = {**os.environ, "PATH": str(bins) + os.pathsep + os.environ["PATH"], "PR": "1", "RUNNER_TEMP": str(tmp_path),
           "PYTHONPATH": str(Path(__file__).parents[1] / "src"), "GITHUB_REPOSITORY": "o/r",
           "GITHUB_EVENT_NAME": "pull_request"}
    for body, status in ((DECL, 0), ("nothing", 1)):
        pull.write_text(json.dumps({"base": {"ref": "main"}, "head": {"sha": topic}, "user": {"login": "Dev"},
                                    "body": body}))
        result = subprocess.run(["bash", "-e", "-c", script], cwd=r.d, env=env, capture_output=True, text=True)
        assert result.returncode == status, result.stdout + result.stderr
        assert "::notice title=aisignoff protection::SIGNOFF.toml\n" in result.stdout
        assert ("declares nothing" in result.stdout) == bool(status)
