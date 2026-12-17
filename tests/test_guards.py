"""Guards (0.27.0): properties that every special case has to keep, so that a new one shows up as a failing
test instead of a review finding.

- Before and after the merge: the levels the check before the merge shows for a pull request (check-pr
  on the merge preview) are the levels its lines have once it has landed, as a merge or a
  squash, for the kinds of content and history that the earlier reviews found differences in.
- The cache: the result of aisignoff's own repository is the same with and without the blame cache."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pr_check import pr_report

TOML = 'version = 4\n\n[history]\nenabled = true\ndefault-branch = "main"\n'
BASE = "AI-Generation: G0\nHuman-Review: H2\nReviewed-by: Dev\nAI-Review: A0\n"
DESCRIPTION = ("AI-Generation: G2\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Dev\n"
               "AI-Review: A1\nAI-Reviewed-by: GPT Sol (OpenAI), new session\nAI-Review-Findings: minor\n")
REPO = Path(__file__).resolve().parent.parent


def git(d, *args, **kw):
    return subprocess.run(["git", "-C", str(d), *args], check=True, capture_output=True, text=True, **kw).stdout.strip()


def commit(d, message):
    git(d, "add", "-A")
    git(d, "commit", "-q", "--allow-empty", "-m", message)


def report(d):
    return by_line(run_report(d)["files"])


def by_line(files):
    out = {}
    for f in files:
        for part in f.get("parts") or []:
            # the levels and the errors: a preview that passes must land as a result that passes
            text = " ".join(str(part[k]) for k in ("AI-Generation", "Human-Review", "AI-Review", "Findings"))
            text += " | " + "; ".join(part["errors"])
            for a, b in part["runs"]:
                for n in range(a, b + 1):
                    out[(f["path"], n)] = text
    return out


def run_report(d):
    env = {**os.environ, "AISIGNOFF_NO_CACHE": "1"}
    for k in ("GITHUB_REF", "GITHUB_EVENT_PATH", "GITHUB_ACTIONS", "GITHUB_EVENT_NAME"):
        env.pop(k, None)
    p = subprocess.run([sys.executable, "-m", "aisignoff", "report", "--json"], cwd=d, capture_output=True,
                       text=True, env=env)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def write(d, name, content):
    p = d / name
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        p.write_bytes(content)
    else:
        p.write_text(content)


def scenario_text(d):
    write(d, "a.py", "".join(f"line {n}\n" for n in range(1, 11)))
    write(d, "b.py", "keep\n")
    commit(d, "base\n\n" + BASE)
    git(d, "switch", "-qc", "pr")
    write(d, "a.py", "".join(f"line {n}\n" if n not in (3, 7) else f"changed {n}\n" for n in range(1, 11)) + "new\n")
    commit(d, "edit\n\nAI-Generation: G1\nAssisted-by: Claude Opus (Anthropic)\n")  # declares nothing (0.27.0)
    write(d, "c.py", "new file\n")
    commit(d, "add")


def scenario_units(d):
    write(d, "fig.png", b"\x00old")
    write(d, "empty.txt", "")
    write(d, "data.bin", b"\x00keep")
    os.symlink("a", d / "link")
    commit(d, "base\n\n" + BASE)
    git(d, "switch", "-qc", "pr")
    write(d, "fig.png", b"\x00new")
    write(d, "empty.txt", "now text\n")
    (d / "link").unlink()
    os.symlink("b", d / "link")
    git(d, "mv", "data.bin", "moved.bin")
    write(d, "new.bin", b"\x00\x01")
    commit(d, "units")


def scenario_rename_and_binary_to_text(d):
    write(d, "old.py", "".join(f"text {n}\n" for n in range(1, 21)))
    write(d, "was_binary", b"\x00x\nline 2\nline 3\n")
    commit(d, "base\n\n" + BASE)
    git(d, "switch", "-qc", "pr")
    git(d, "mv", "old.py", "new.py")
    write(d, "new.py", "".join(f"text {n}\n" if n != 5 else "edited\n" for n in range(1, 21)))
    write(d, "was_binary", "x\nline 2\nline 3\n")
    commit(d, "rename and binary to text")


def scenario_main_moved_on(d):
    write(d, "a.py", "".join(f"line {n}\n" for n in range(1, 11)))
    commit(d, "base\n\n" + BASE)
    git(d, "switch", "-qc", "pr")
    write(d, "a.py", "".join(f"line {n}\n" if n != 8 else "pr\n" for n in range(1, 11)))
    commit(d, "pr")
    git(d, "switch", "-q", "main")
    write(d, "a.py", "".join(f"line {n}\n" if n != 2 else "main\n" for n in range(1, 11)))
    commit(d, "main meanwhile\n\n" + BASE)
    git(d, "switch", "-q", "pr")
    git(d, "merge", "-q", "--no-edit", "main")  # the branch takes the default branch in


def scenario_whitespace(d):
    write(d, "a.py", "if x:\n    y()\nz()\n")
    commit(d, "base\n\n" + BASE)
    git(d, "switch", "-qc", "pr")
    write(d, "a.py", "if x:\n        y()\nz()  \nw()\n")
    commit(d, "reindent and add")


SCENARIOS = [scenario_text, scenario_units, scenario_rename_and_binary_to_text, scenario_main_moved_on,
             scenario_whitespace]


@pytest.mark.parametrize("method", ["merge", "squash"])
@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda f: f.__name__.removeprefix("scenario_"))
def test_the_check_before_the_merge_shows_what_lands(tmp_path, scenario, method):
    d = tmp_path / "repo"
    d.mkdir()
    git(d, "init", "-q", "-b", "main")
    git(d, "config", "user.name", "Dev")
    git(d, "config", "user.email", "d@x")
    git(d, "config", "commit.gpgsign", "false")
    (d / "SIGNOFF.toml").write_text(TOML)  # merge and squash commits are read alike (0.29: no merge-method)
    commit(d, "init\n\n" + BASE)
    scenario(d)
    description = tmp_path / "description.md"
    description.write_text(DESCRIPTION)
    # the merge preview, as a pull request's CI run checks it out
    git(d, "switch", "-q", "--detach", "main")
    git(d, "merge", "-q", "--no-ff", "pr", "-m", "Merge preview")
    before = by_line(pr_report(d, description, preview="pr")["files"])
    assert all(text.endswith(" | ") for text in before.values()), before  # a preview without errors
    # landed
    git(d, "switch", "-q", "main")
    if method == "merge":
        git(d, "merge", "-q", "--no-ff", "pr", "-m", "Merge pull request #1\n\n" + DESCRIPTION)
    else:
        git(d, "merge", "-q", "--squash", "pr")
        commit(d, "A pull request (#1)\n\n" + DESCRIPTION)
    after = report(d)
    assert before == after


def test_the_cache_doesnt_change_the_result_of_this_repository(tmp_path):
    if not (REPO / ".git").exists() or git(REPO, "rev-parse", "--is-shallow-repository") == "true":
        pytest.skip("needs aisignoff's whole history")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(REPO), str(clone)], check=True)
    head = git(REPO, "rev-parse", "HEAD")
    git(clone, "checkout", "-q", "--detach", head)
    git(clone, "branch", "-f", "main", head)  # HEAD as the default branch: every line has landed
    env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}

    def run(*extra):
        p = subprocess.run([sys.executable, "-m", "aisignoff", "report", "--json", "--landed"], cwd=clone,
                           capture_output=True, text=True, env={**env, **dict(extra)})
        assert p.returncode == 0, p.stderr
        return json.loads(p.stdout)

    uncached = run(("AISIGNOFF_NO_CACHE", "1"))
    assert run() == uncached  # fills the cache
    assert run() == uncached  # reads it
    shutil.rmtree(clone / ".git" / "aisignoff", ignore_errors=True)
