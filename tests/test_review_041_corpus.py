"""The corpus manifest hashes what a case asserts and builds, not its prose (0.41.0, GPT Sol's third finding and Claude
Opus's sixth of the review of 0.40.0): a case's description and its comments are left out of the hash, so that
correcting them is no change of the baseline; a change of a step or an expectation changes the line."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def manifest():
    spec = importlib.util.spec_from_file_location("corpus_manifest", ROOT / "scripts" / "corpus_manifest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CASE = ('description = "what it shows"\ncontract = "5.1"\n[[step]]\nwrite = { "f.py" = ["a"] }\ncommit = "init"\n'
        '[expect]\n"f.py" = ["G0 H0 A0 F-"]\n')


def test_the_description_and_comments_are_not_hashed():
    m = manifest()
    base = m.digest(CASE)
    assert m.digest(CASE.replace("what it shows", "what it shows, said better")) == base
    assert m.digest("# a comment\n" + CASE.replace('commit = "init"', 'commit = "init"  # why')) == base
    assert m.digest(CASE.replace('contract = "5.1"', 'contract  =  "5.1"')) == base  # layout
    # what it asserts and builds is hashed
    assert m.digest(CASE.replace("G0 H0 A0 F-", "G0 H0 A1 F-")) != base
    assert m.digest(CASE.replace('["a"]', '["b"]')) != base
    # 0.43.0: the section a case cites is a reference, which the coverage test checks, not what it asserts
    assert m.digest(CASE.replace('contract = "5.1"', 'contract = "5.2"')) == base
    assert m.digest(CASE + "lint = 1\n") != base


def test_the_manifest_matches_the_cases():
    assert manifest().problems() == []


def test_no_case_is_named_for_a_rule_that_is_gone():
    names = [p.name for p in (ROOT / "tests" / "conformance" / "cases").glob("*.toml")]
    assert not [n for n in names if "stale" in n or "last-commit" in n], names
