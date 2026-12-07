"""The conformance corpus (tests/conformance): the results the 1.0 contract keeps for all of 1.x."""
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


def test_the_corpus_covers_section_5():
    import tomllib
    pinned = {tomllib.loads(c.read_text(encoding="utf-8")).get("contract", "") for c in runner.cases()}
    for section in ("5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7", "5.8"):
        assert any(p == section or p.startswith(section + " ") for p in pinned), f"no case pins contract {section}"
