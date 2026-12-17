"""The conformance corpus (tests/conformance): the results the 1.0 contract keeps for all of 1.x."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "conformance"))
import runner  # noqa: E402

PARAMS = [(case, land) for case in runner.cases() for land in runner.variants(case)]


@pytest.mark.parametrize("case,land", PARAMS, ids=[f"{c.stem}-{land}" for c, land in PARAMS])
def test_conformance(case, land, tmp_path):
    problems = runner.run(case, tmp_path / "repo", land)
    assert not problems, "\n".join(problems)


CASE_113 = runner.CASES / "113-history-adoption-validates-the-proposed-gate.toml"


@pytest.mark.parametrize("land", runner.variants(CASE_113))
def test_a_case_does_not_depend_on_the_callers_git_host(land, tmp_path, monkeypatch):
    """GIT_HOST=GitHub is invalid (uppercase), so Protection would be 2 instead of the 1 that case 113 expects."""
    monkeypatch.setenv("GIT_HOST", "GitHub")
    problems = runner.run(CASE_113, tmp_path / "repo", land)
    assert not problems, "\n".join(problems)


# numbers of cases that are gone; a number is never given again, so that a case named somewhere stays the same case
RETIRED = {1, 6, 11, 12, 15, 22, 25, 28, 29, 33, 34, 38, 40, 52, 53, 59, 66, 69, 70, 71, 72, 74, 78, 81, 84, 89, 91,
           101, 102, 103, 104, 109}


def test_a_case_number_is_used_once():
    numbers = [int(case.name.split("-")[0]) for case in runner.cases()]
    assert len(numbers) == len(set(numbers)), "two cases have one number"
    assert not RETIRED & set(numbers), "a new case takes the next number, not one of a removed case"
    assert set(range(1, max(numbers) + 1)) == RETIRED | set(numbers), "add the number of a removed case to RETIRED"


@pytest.mark.parametrize("args", [["--version"], ["--no-such-option"], ["lint"]])
def test_a_command_of_the_runner_is_a_command_of_its_own(args, tmp_path, monkeypatch):
    """The exit code, both outputs and the environment are those of python -m aisignoff (the runner forks its commands
    where the system can)."""
    monkeypatch.chdir(tmp_path)
    for extra in ({"COLUMNS": "60"}, {"COLUMNS": "200"}):
        env = {**os.environ, **extra}
        r = subprocess.run([sys.executable, "-m", "aisignoff", *args], capture_output=True, text=True, env=env)
        assert runner.COMMANDS.run(args, env) == (r.returncode, r.stdout + r.stderr)


def test_the_corpus_covers_sections_4_and_5():
    import tomllib
    pinned = {section for case in runner.cases()
              for section in tomllib.loads(case.read_text(encoding="utf-8")).get("contract", "").split()}
    for section in ("4.2", "4.3", "4.4", "4.4.3", "4.4.4", "4.4.7", "4.5", "5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7", "5.8",
                    "6.7"):
        assert section in pinned, f"no case pins contract {section}"


def test_every_case_file_has_its_line_in_the_manifest():
    """tests/conformance/cases.sha256 marks the state of the corpus the contract binds (section 3): adding a case adds
    a line, and changing the line of an existing case changes the baseline, which needs a fix under section 3 with a
    Levels entry in the changelog, or 2.0. scripts/corpus_manifest.py writes it."""
    import importlib.util
    script = Path(__file__).resolve().parent.parent / "scripts" / "corpus_manifest.py"
    spec = importlib.util.spec_from_file_location("corpus_manifest", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    problems = module.problems()
    assert not problems, "\n".join(problems) + f"\n{module.RULE}. Write the manifest with: " \
                                               "python scripts/corpus_manifest.py"
