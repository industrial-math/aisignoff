"""Loading the reviews compares no entry with all the others (0.59.0): the work per entry doesn't grow with their
number. Counted, not timed. Findings 10 (GPT Astra) and 7 (GPT Sol) of the reviews of 0.58.0."""
import pytest

from aisignoff.config import Attestation
from aisignoff.project import Project
from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import proposal


def entry(findings="none", reviewer="Nova"):
    return (f'[[attestations]]\ncommit = "self"\npath = "f.py"\nAI-Review = "A1"\nAI-Reviewed-by = "{reviewer}"\n'
            f'AI-Review-Findings = "{findings}"\n')


@pytest.fixture
def comparisons(monkeypatch):
    calls, equal = [], Attestation.__eq__
    monkeypatch.setattr(Attestation, "__eq__", lambda a, b: calls.append(1) or equal(a, b))
    return calls


@pytest.mark.parametrize("landed", [True, False])
def test_the_comparisons_per_entry_dont_grow(tmp_path, monkeypatch, comparisons, landed):
    counts = []
    for n in (20, 40):
        (tmp_path / str(n)).mkdir()
        r = proposal(tmp_path / str(n), monkeypatch)
        if landed:
            r.g("switch", "-q", "main")
        r.write("f.py", ["edited"])
        r.write("reviews/many.toml", [entry()] * n)
        r.commit("many entries\n\n" + DECL)
        comparisons.clear()
        project = Project(r.d)
        project.results(quiet=True)
        assert len(project.history.attestation_keys) == n  # equal entries stay entries of their own
        counts.append(len(comparisons) / n)
    assert counts[0] == counts[1]


def test_order_duplicates_and_the_reset_stay(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write("f.py", ["reset"])
    r.write("reviews/a.toml", [entry("critical", "Old")])
    since = r.commit("a review that is reset\n\n" + DECL)
    r.write("f.py", ["edited"])
    r.write("reviews/c.toml", [entry("minor", "First"), entry("minor", "First"), entry("none", "Second")])
    r.commit("three entries\n\n" + DECL)
    r.write("SIGNOFF.toml", [HIST.replace("[history]", f'[history]\nai-reviews-since = "{since}"')])
    r.commit("reset\n\n" + DECL)
    project = Project(r.d)
    line, = [p for res in project.results(quiet=True) if res.path == "f.py" for p in res.parts]
    assert [(a.filename, a.index) for a, _ in project.history.attestation_keys] == [
        ("reviews/c.toml", 1), ("reviews/c.toml", 2), ("reviews/c.toml", 3)]
    assert [(a.filename, a.index) for a in project.history.gone] == [("reviews/a.toml", 1)]
    assert (line.declaration.ai_reviewed_by, line.declaration.findings) == (("First", "Second"), "minor")
