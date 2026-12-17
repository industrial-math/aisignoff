"""0.38.0, the review of 0.37.0 for 1.0 (interface 3): the conformance corpus as a baseline. The runner doesn't depend
on the CI run's environment, and reads every key of a case or refuses it; the source distribution ships the cases."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "conformance"))
import runner  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PREVIEW_CASE = runner.CASES / "60-a-self-record-reviews-the-lines-of-its-change.toml"


# ---------------------------------------------------------------- the runner and section 8 of the contract
@pytest.mark.parametrize("variable,value", [
    ("GITHUB_ACTIONS", "true"),
    ("GITHUB_REF", "refs/heads/gh-readonly-queue/main/pr-7-abc"),
    ("GITHUB_EVENT_PATH", "event.json"),
])
def test_a_ci_variable_doesnt_change_a_case(tmp_path, monkeypatch, variable, value):
    if variable == "GITHUB_EVENT_PATH":
        event = tmp_path / value
        event.write_text(json.dumps({"repository": {"default_branch": "develop"}}))
        value = str(event)
    monkeypatch.setenv(variable, value)
    assert runner.run(PREVIEW_CASE, tmp_path / "repo", "squash") == []


# ---------------------------------------------------------------- what the runner can't read is an error
def case(tmp_path, text):
    path = tmp_path / "99-test.toml"
    path.write_text(text)
    return path


BASE = ('description = "x"\ncontract = "5.1"\n[[step]]\nwrite = { "f.py" = ["a"] }\ncommit = "init"\n')


@pytest.mark.parametrize("text,what", [
    (BASE + 'expected = 1\n', "unknown key 'expected'"),
    (BASE.replace("commit = ", "comit = "), "unknown key 'comit'"),
    (BASE + '[[step]]\nbranch = "pr"\nexpect = { "f.py" = ["G0 H0 A0 F-"] }\n', "'expect' goes with preview"),
    (BASE + '[[step]]\nbranch = "pr"\nlint = 1\n', "'lint' goes with preview"),
    (BASE + '[[step]]\nland_pr = { branch = "pr", mesage = "x" }\n', "unknown key 'mesage' in land_pr"),
])
def test_a_key_the_runner_doesnt_read_is_an_error(tmp_path, text, what):
    problems = runner.run(case(tmp_path, text), tmp_path / "repo", "merge")
    assert any(what in p for p in problems), problems


def test_every_case_of_the_corpus_is_readable():
    import tomllib
    for c in runner.cases():
        assert runner.check_case(tomllib.loads(c.read_text(encoding="utf-8")), c.stem) == []


def test_the_source_distribution_ships_the_cases_and_the_manifest():
    text = (ROOT / "MANIFEST.in").read_text()
    assert "recursive-include tests/conformance/cases *.toml" in text and "tests/conformance/cases.sha256" in text
