"""Whether a reviewer is independent of the writers is judged with one set of names (0.59.0): the check of the entry,
where a later review has no writer yet, and the check with the writers of each line it covers. An entry that still has
its report in AI-Reviewed-by fails for that, and the report turns into a reviewer in neither place. Reproductions of
GPT Astra's fifth finding of the review of 0.58.0."""
import json

import pytest

from test_review_018 import no_ci  # noqa: F401
from test_review_059_report_key import MOVE_IT, OTHER, RANKED, WRITER, verdict
from test_split_checks import GATE, STRICT, proposal

SAME = "names only models that wrote it"
UNRANKED = "isn't a model of the gate's ranking"


@pytest.fixture(params=["unranked", "ranked"])
def r(request, tmp_path, monkeypatch):
    gate = RANKED if request.param == "ranked" else STRICT.replace('"A1"', '"A2"')
    return proposal(tmp_path, monkeypatch, **{GATE: gate})


def review(r, target, reviewer, report, name="reviews/report"):
    """A review of f.py (self: of an edit of it), with its report in the file NAME."""
    if target == "self":
        r.write("f.py", ["edited"])
        r.commit("edit")
        lines = ['commit = "self"', 'path = "f.py"', f'blob = "{r.g("rev-parse", "HEAD:f.py")}"']
    elif target == "content":
        lines = ['path = "f.py"', f'blob = "{r.g("rev-parse", "main:f.py")}"']
    else:
        lines = [f'commit = "{r.g("rev-parse", "main")}"'] + ['path = "f.py"'] * (target == "commit and path")
    r.write(name, ["the report"])
    r.write("reviews/new.toml", ["[[attestations]]", *lines, 'AI-Review = "A2"', f"AI-Reviewed-by = {json.dumps(reviewer)}",
                                 *([f'AI-Review-Report = "{name}"'] if report else []), 'AI-Review-Findings = "none"'])
    r.commit("review")


TARGETS = ["self", "commit", "commit and path", "content"]


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("name", ["reviews/report", "reviews/report.md"])
def test_a_report_among_the_names_gives_the_writer_no_independence(r, target, name):
    review(r, target, [WRITER, name], False, name)
    code, out = verdict(r)
    assert code == 1 and MOVE_IT in out and SAME in out and UNRANKED not in out, out


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("name", ["reviews/report", "reviews/report.md"])
def test_a_report_among_the_names_is_the_only_thing_wrong_with_an_independent_review(r, target, name):
    review(r, target, [OTHER, name], False, name)
    code, out = verdict(r)
    assert code == 1 and MOVE_IT in out and SAME not in out and UNRANKED not in out, out


@pytest.mark.parametrize("target", TARGETS)
def test_the_key_decides_nothing_about_who_reviewed(r, target):
    review(r, target, OTHER, True)
    assert verdict(r)[0] == 0
    record = r.d / "reviews/new.toml"
    record.write_text(record.read_text().replace(OTHER, WRITER))
    r.commit("by the writer")
    code, out = verdict(r)
    assert code == 1 and SAME in out, out


def test_names_are_shown_as_written(r):
    review(r, "commit", [OTHER, "reviews/report"], False)
    code, out = r.cli("report", "--json")
    line = next(f for f in json.loads(out)["files"] if f["path"] == "f.py")
    assert line["AI-Reviewed-by"] == [OTHER, "reviews/report"]
