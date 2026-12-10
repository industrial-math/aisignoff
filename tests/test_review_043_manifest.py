"""The corpus manifest (0.43.0, GPT Sol's eighth and Claude Opus's seventh finding of the review of 0.42.0): a case's
"contract" key is a reference, checked by the coverage test, and is left out of its hash like "description"; and the
manifest has a line for tests/conformance/runner.py itself (its hash as a file), since the runner gives the cases their
meaning."""
import hashlib

from test_review_041_corpus import CASE, ROOT, manifest


def test_the_section_a_case_cites_isnt_hashed():
    m = manifest()
    assert m.digest(CASE.replace('contract = "5.1"', 'contract = "4.4 5.5"')) == m.digest(CASE)
    assert m.digest(CASE.replace('contract = "5.1"\n', "")) == m.digest(CASE)


def test_the_runner_has_its_line():
    runner = ROOT / "tests" / "conformance" / "runner.py"
    lines = (ROOT / "tests" / "conformance" / "cases.sha256").read_text(encoding="utf-8").splitlines()
    assert f"{hashlib.sha256(runner.read_bytes()).hexdigest()}  runner.py" in lines


def test_a_change_of_the_runner_is_seen(tmp_path):
    m = manifest()
    copy = tmp_path / "runner.py"
    copy.write_bytes(m.RUNNER.read_bytes() + b"# a change\n")
    m.RUNNER = copy
    assert m.problems() == ["runner.py: the runner differs from its line in the manifest"]
