"""The findings axis: the highest finding that the last independent AI review (A1-A3) of a line
left open, F0-F3, and F- for lines that no such review has covered since they last changed. A
finding is recorded, never a threshold: lint passes with it."""
import json

import pytest

from aisignoff import visualize
from aisignoff.cli import main
from aisignoff.config import ConfigError
from aisignoff.model import counted_findings
from aisignoff.project import Project

from test_aisignoff import write
from test_history import BASE_TOML, commit, edit_lines, git, repo  # noqa: F401

REVIEWED = ("AI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"
            "AI-Review: A2\nAI-Reviewed-by: GPT Sol (OpenAI), reviews/r.md\nAI-Review-Findings: {findings}\n")
UNREVIEWED = ("AI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane\n"
              "AI-Review: A0\n")


def reviewed(findings):
    return REVIEWED.format(findings=findings)


def commit_reviewed(repo, title, findings, level="A2", reviewer="GPT Sol (OpenAI), reviews/r.md"):
    """A change landed with its own AI review: a record file with commit = "self" that the commit landing the change
    adds (0.37.0; before, its message declared the review). FINDINGS None: the record gives none."""
    folder = repo / "reviews"
    n = len(list(folder.glob("self-*.toml"))) + 1 if folder.is_dir() else 1
    write(repo, f"reviews/self-{n:02d}.toml", f'[[attestations]]\ncommit = "self"\nAI-Review = "{level}"\n'
          f'AI-Reviewed-by = "{reviewer}"\n' + (f'AI-Review-Findings = "{findings}"\n' if findings else ""))
    return commit(repo, title, UNREVIEWED)


def findings(root, path="solver.py"):
    """The findings level of each line of a file."""
    r = next(r for r in Project(root).results() if r.path == path)
    out = []
    for p in r.parts:
        for a, b in p.runs:
            out += [(n, counted_findings(p.declaration, p.errors)) for n in range(a, b + 1)]
    return [lv for _, lv in sorted(out)]


def lint(root, capsys, *args):
    capsys.readouterr()
    code = main(["--root", str(root), "lint", *args])
    return code, capsys.readouterr().out


@pytest.fixture
def landed(repo):
    """solver.py: lines 3-5 landed with a review that found a major problem."""
    write(repo, "reviews/r.md", "# review\n")
    edit_lines(repo, [3, 4, 5])
    commit_reviewed(repo, "AI change, reviewed", "major")
    return repo


def test_a_finding_is_recorded_not_a_threshold(landed, capsys):
    assert findings(landed) == ["F-", "F-", "F2", "F2", "F2", "F-", "F-", "F-", "F-", "F-"]
    code, out = lint(landed, capsys)
    assert code == 0, out


def test_lines_a_later_change_touches_go_back_to_unreviewed(landed):
    # the fix without a review of its own: the fixed line is unreviewed, never clean
    edit_lines(landed, [4], "fixed")
    commit(landed, "fix", UNREVIEWED)
    assert findings(landed)[2:5] == ["F2", "F-", "F2"]
    # a pull request without a review leaves the other lines as they are
    edit_lines(landed, [9], "more")
    commit(landed, "unrelated", UNREVIEWED)
    assert findings(landed)[2:5] == ["F2", "F-", "F2"] and findings(landed)[8] == "F-"


def test_only_a_new_review_sets_its_lines_clean(landed):
    edit_lines(landed, [3, 4, 5], "fixed")
    commit_reviewed(landed, "fix, reviewed again", "none")
    assert findings(landed)[2:5] == ["F0", "F0", "F0"]
    edit_lines(landed, [7], "next")
    commit_reviewed(landed, "next, a minor finding", "minor")
    edit_lines(landed, [8], "trivial")
    commit_reviewed(landed, "a trivial finding counts as clean", "trivial")
    edit_lines(landed, [9], "critical")
    commit_reviewed(landed, "a critical finding", "critical")
    assert findings(landed)[6:9] == ["F1", "F0", "F3"]


def test_an_a1_review_gives_findings(repo):
    # a context-free check by the same model is a reference for what a different model finds
    a1 = {"level": "A1", "reviewer": "Claude Opus, new session"}
    edit_lines(repo, [1])
    commit_reviewed(repo, "A1 with findings", "none", **a1)
    edit_lines(repo, [2])
    commit_reviewed(repo, "A1, a major finding", "major", **a1)
    # a landed record of A1 without findings (from before A1 gave findings) leaves its lines at F-
    edit_lines(repo, [3])
    commit_reviewed(repo, "A1 without findings", None, **a1)
    assert findings(repo)[:3] == ["F0", "F2", "F-"]
    # a message's findings line isn't read (0.37.0), as its AI review isn't
    edit_lines(repo, [4])
    commit(repo, "A0 with a findings line", UNREVIEWED + "AI-Review-Findings: none\n")
    assert findings(repo)[3] == "F-"


def test_an_attestation_is_a_review_of_the_whole_file(landed, capsys, monkeypatch):
    monkeypatch.chdir(landed)
    # a review of the file as it is: its findings for every line, the newer ones over the commit's
    assert main(["--root", str(landed), "attest", "solver.py", "-a", "A2", "--findings", "minor",
                 "--ai-reviewed-by", "GPT Sol (OpenAI)", "--report", "reviews/file.md"]) == 0
    commit(landed, "attest", UNREVIEWED.replace("G3\nAssisted-by: Claude Opus (Anthropic)", "G0"))
    assert findings(landed) == ["F1"] * 10
    # an A1 attestation is a review too, but a shallower one: it can't clear what the A2 found (1.0)
    assert main(["--root", str(landed), "attest", "solver.py", "-a", "A1", "--findings", "none",
                 "--ai-reviewed-by", "Claude Opus, new session"]) == 0
    assert findings(landed) == ["F1"] * 10
    # recorded, so that the next review is a review of its own, not a second round of this one (0.38.0)
    commit(landed, "attest again", UNREVIEWED.replace("G3\nAssisted-by: Claude Opus (Anthropic)", "G0"))
    # another review at the A2's depth can
    assert main(["--root", str(landed), "attest", "solver.py", "-a", "A2", "--findings", "none",
                 "--ai-reviewed-by", "GPT Terra (OpenAI)", "--report", "reviews/again.md"]) == 0
    assert findings(landed) == ["F0"] * 10
    # what changes after it is unreviewed again
    edit_lines(landed, [6], "after")
    commit(landed, "after the attestation", UNREVIEWED)
    assert findings(landed)[5] == "F-" and findings(landed)[4] == "F0"


def test_attest_needs_the_findings_of_an_independent_review(repo, capsys, monkeypatch):
    monkeypatch.chdir(repo)
    capsys.readouterr()
    assert main(["--root", str(repo), "attest", "solver.py", "-a", "A2", "--ai-reviewed-by", "GPT Sol (OpenAI)"]) == 2
    assert "give --findings" in capsys.readouterr().err
    assert main(["--root", str(repo), "attest", "solver.py", "-a", "A1", "--ai-reviewed-by", "Claude Opus, new session"]) == 2
    assert "an AI review of A1 records what it found: give --findings" in capsys.readouterr().err
    assert main(["--root", str(repo), "attest", "solver.py", "--findings", "none"]) == 2
    assert "-a A1, A2 or A3" in capsys.readouterr().err


def test_a_review_recorded_later_counts_on_the_lines_it_saw(landed, capsys, monkeypatch):
    # 0.29: reviews count in the order they were recorded, also one of older content recorded later with --at; it
    # covers only the lines that content had, so a line changed since keeps the newer review
    monkeypatch.chdir(landed)
    old = git(landed, "rev-parse", "HEAD")
    edit_lines(landed, [7], "later")
    commit(landed, "later change", UNREVIEWED)
    args = ["--root", str(landed), "attest", "solver.py", "-a", "A2"]
    assert main([*args, "--findings", "major", "--ai-reviewed-by", "GPT Sol (OpenAI)", "--report", "reviews/new.md"]) == 0
    commit(landed, "attest the current file", UNREVIEWED.replace("G3\nAssisted-by: Claude Opus (Anthropic)", "G0"))
    assert findings(landed) == ["F2"] * 10
    assert main([*args, "--at", old, "--findings", "none", "--ai-reviewed-by", "GPT Sol (OpenAI)", "--report", "reviews/old.md"]) == 0
    assert findings(landed) == ["F0"] * 6 + ["F2"] + ["F0"] * 3


def test_diff_lists_the_findings_of_an_attestation(landed, capsys, monkeypatch):
    monkeypatch.chdir(landed)
    base = git(landed, "rev-parse", "HEAD")
    assert main(["--root", str(landed), "attest", "solver.py", "-a", "A2", "--findings", "major",
                 "--ai-reviewed-by", "GPT Sol (OpenAI)", "--report", "reviews/file.md"]) == 0
    capsys.readouterr()
    assert main(["--root", str(landed), "diff", base]) == 0
    assert "solver.py  A2, findings: major" in capsys.readouterr().out
    assert main(["--root", str(landed), "diff", base, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["attested"][0]["findings"] == "major"


@pytest.mark.parametrize("value", ["none", "high"])
def test_a_landed_messages_review_and_findings_line_arent_read(repo, capsys, value):
    # 0.37.0: a message declares no AI review, so its findings line, valid or not, is ignored: A0, F-, no error
    write(repo, "reviews/r.md", "# review\n")
    edit_lines(repo, [1])
    commit(repo, "reviewed in the message", reviewed(value))
    assert findings(repo)[0] == "F-"
    code, out = lint(repo, capsys)
    assert code == 0 and "name an AI review in their message" in out, out


def test_reports_show_the_findings_axis(landed, capsys, tmp_path):
    tree = visualize.build_tree(landed, Project(landed).results())
    solver = next(c for c in tree["children"] if c["name"] == "solver.py")
    assert solver["counts"]["Findings"]["lines"] == {"F2": 3, "F-": 7}
    # reviews/r.md, landed with it, is in the review folder: a record, not content
    assert tree["counts"]["Findings"]["files"]["F2"] == pytest.approx(0.3)
    assert "Findings" in visualize.render_text(tree).splitlines()[0]
    capsys.readouterr()
    assert main(["--root", str(landed), "report"]) == 0
    out = capsys.readouterr().out
    assert "Findings (left open by the independent AI reviews)" in out and "F2" in out and "Major finding open" in out
    assert main(["--root", str(landed), "report", "--html", str(tmp_path.parent / f"{tmp_path.name}-r.html")]) == 0
    html = (tmp_path.parent / f"{tmp_path.name}-r.html").read_text()
    assert '"key":"Findings"' in html and '"unset":"F-"' in html and "GAP" not in html
    assert main(["--root", str(landed), "badge", "--out", str(tmp_path.parent / f"{tmp_path.name}-badges"), "--weight", "lines"]) == 0
    badge = json.loads((tmp_path.parent / f"{tmp_path.name}-badges" / "aisignoff-findings.json").read_text())
    assert badge["color"] == "orange" and badge["message"].startswith("F2 "), badge


def test_without_history_an_annotation_gives_the_findings(tmp_path):
    write(tmp_path, "SIGNOFF.toml", 'version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\n'
                                    'Human-Review = "H1"\nReviewed-by = "J"\nAI-Review = "A2"\n'
                                    'AI-Reviewed-by = "GPT Sol (OpenAI)"\nAI-Review-Findings = "minor"\n')
    write(tmp_path, "a.py", "x\n")
    (r,) = Project(tmp_path).results()  # static declarations (no [history]): the annotation declares all three
    assert counted_findings(r.declaration, r.errors) == "F1"
