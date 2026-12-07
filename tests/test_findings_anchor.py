"""1.0: the findings of a line are anchored at its deepest review. Of the AI reviews (A1-A3) with findings that cover
a line, the anchor is the last one recorded at the highest level; the line's findings are the most severe of the
anchor and every review recorded after it. A shallower review can raise a finding, never clear it (contract 5.5)."""
import json

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0\n"
BY = {"A1": "Claude Opus 5 (Anthropic), new session", "A2": "GPT Sol 6 (OpenAI), reviews/r.md",
      "A3": "GPT Sol 6 (OpenAI), reviews/r.md"}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("reviews/r.md", ["report"])
    r.write("f.py", [str(n) for n in range(6)])
    r.sha = r.commit("f\n\n" + D0)
    r.n = 0
    return r


def review(repo, level, findings, scope=None):
    """Record a review of f.py (as it is, or of the lines of commit SCOPE) in a new record file."""
    repo.n += 1
    where = f'commit = "{scope}"\npath = "f.py"' if scope else f'path = "f.py"\nblob = "{repo.g("rev-parse", "HEAD:f.py")}"'
    repo.write(f"reviews/{repo.n}.toml", [f'[[attestations]]\n{where}\nAI-Review = "{level}"\n'
                                          f'AI-Reviewed-by = "{BY[level]}"\nAI-Review-Findings = "{findings}"'])
    repo.commit(f"review {repo.n}\n\n" + D0)


def lines(repo):
    code, out = repo.cli("report", "--json")
    assert code == 0, out
    f = next(x for x in json.loads(out)["files"] if x["path"] == "f.py")
    out = []
    for p in f["parts"]:
        for a, b in p["runs"]:
            out += [(p["AI-Review"], p["Findings"], tuple(p["AI-Reviewed-by"]))] * (b - a + 1)
    return out


@pytest.mark.parametrize("steps,expected", [
    ([("A3", "critical"), ("A1", "none")], ("A3", "F3")),            # a cheaper review can't hide a finding
    ([("A3", "none"), ("A1", "critical"), ("A1", "none")], ("A3", "F3")),  # nor clear what a later one raised
    ([("A2", "major"), ("A3", "none")], ("A3", "F0")),               # a deeper review clears
    ([("A2", "major"), ("A2", "none")], ("A2", "F0")),               # and one as deep
    ([("A3", "none"), ("A1", "minor")], ("A3", "F1")),               # any later review raises
    ([("A1", "major"), ("A1", "trivial")], ("A1", "F0")),            # the newest of the same depth counts
])
def test_the_findings_are_anchored_at_the_deepest_review(repo, steps, expected):
    for level, found in steps:
        review(repo, level, found)
    assert {x[:2] for x in lines(repo)} == {expected}


def test_the_owners_review_is_an_anchor_too(repo):
    repo.write("f.py", ["new"] + [str(n) for n in range(1, 6)])
    repo.commit("g\n\nAI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A2\n"
                "AI-Reviewed-by: GPT Sol 6 (OpenAI), reviews/r.md\nAI-Review-Findings: minor\n")
    review(repo, "A1", "none")
    assert lines(repo)[0][:2] == ("A2", "F1")
    assert lines(repo)[1][:2] == ("A1", "F0")  # the lines the A2 didn't review


def test_a_broken_owner_review_isnt_replaced_by_a_shallower_one(repo):
    # 0.33.1: no replacement rule. An A2 that names no reviewer stays the line's A2 and critical finding, and lint
    # fails, until [history] ai-reviews-since starts the reviews fresh
    repo.write("f.py", ["new"] + [str(n) for n in range(1, 6)])
    sha = repo.commit("g\n\nAI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A2\n"
                      "AI-Review-Findings: critical\n")
    review(repo, "A1", "none")
    assert lines(repo)[0][0] == "A2"  # an error on the AI axis: its findings count as unknown (F-)
    assert repo.cli("lint")[0] == 1
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{sha}"\n')
    repo.commit("start fresh\n\n" + D0)
    assert lines(repo)[0][:2] == ("A1", "F0") and repo.cli("lint")[0] == 0


def test_a_deeper_review_of_one_commits_lines_anchors_only_those(repo):
    repo.write("f.py", ["new"] + [str(n) for n in range(1, 6)])
    sha = repo.commit("g\n\n" + D0)
    review(repo, "A3", "critical", scope=sha)
    review(repo, "A1", "none")
    got = lines(repo)
    assert got[0][:2] == ("A3", "F3") and {x[:2] for x in got[1:]} == {("A1", "F0")}


def test_on_a_tie_of_ai_review_levels_the_names_are_those_of_the_review_recorded_last(repo):
    review(repo, "A2", "minor")
    repo.n += 1
    repo.write(f"reviews/{repo.n}.toml", ['[[attestations]]\npath = "f.py"\n'
                                          f'blob = "{repo.g("rev-parse", "HEAD:f.py")}"\nAI-Review = "A2"\n'
                                          'AI-Reviewed-by = "GPT Terra 6 (OpenAI), reviews/r.md"\nAI-Review-Findings = "none"'])
    repo.commit("second\n\n" + D0)
    assert {x for x in lines(repo)} == {("A2", "F0", ("GPT Terra 6 (OpenAI), reviews/r.md",))}
