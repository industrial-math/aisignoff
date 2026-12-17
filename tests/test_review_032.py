"""The findings of the independent review (GPT Sol) of 0.32.0 against the 1.0 contract."""
import json
import os
import subprocess
import sys

import pytest

from aisignoff.history import parse_checkboxes
from aisignoff.model import findings_value
from pr_check import check_pr, pr_report
from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0\n"
A1 = 'AI-Review = "A1"\nAI-Reviewed-by = "Claude Opus 5 (Anthropic), new session"\nAI-Review-Findings = "{f}"'


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("a.py", ["a"])
    r.commit("init\n\n" + D0)
    return r


def desc(tmp_path, text=D0):
    d = tmp_path / "d.md"
    d.write_text(text)
    return str(d)


def part(repo, path, *keys):
    code, out = repo.cli("report", "--json")
    assert code == 0, out
    f = next(x for x in json.loads(out)["files"] if x["path"] == path)
    return [[p["runs"], *[p[k] for k in keys]] for p in f["parts"]]


# ---------------------------------------------------------------- major 1, 2: what a recorded review repairs
def test_a_correction_of_the_human_review_is_judged_without_the_commits_ai_review(repo):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\nAI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A2\nAI-Review-Findings: none\n")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H1"\nReviewed-by = "Jane"\n')
    repo.commit("correct\n\n" + D0)
    code, out = repo.cli("lint")
    assert "[[commits]] entry" not in out, out  # the line's own AI review is the line's error, not the entry's


def test_a_recorded_review_replaces_an_owner_review_that_breaks_any_rule_of_the_ai_axis(repo):
    # an owner review that lint fails on the AI axis, whatever the rule (here: A0 with a reviewer named)
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\nAI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0\n"
                      "AI-Reviewed-by: GPT Sol 6 (OpenAI), r.md\n")
    assert repo.cli("lint")[0] == 0  # 0.37.0: a message's AI review isn't read, so it breaks no rule
    repo.write("reviews/r.toml", [f'[[attestations]]\ncommit = "{sha}"\n' + A1.format(f="none")])
    repo.commit("review\n\n" + D0)
    assert part(repo, "f.py", "AI-Review", "Findings") == [[[[1, 1]], "A1", "F0"]]
    assert repo.cli("lint")[0] == 0


# ---------------------------------------------------------------- major 3: no diff driver's algorithm
def test_a_diff_drivers_algorithm_doesnt_change_the_preview(repo, tmp_path):
    repo.write("f", [" a", " ", "a", " c"])
    repo.write(".gitattributes", ["f diff=custom"])
    repo.commit("f\n\nAI-Generation: G3\nAssisted-by: M\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0\n")
    repo.g("switch", "-qc", "pr")
    repo.write("f", [" a", " c", " ", "a", "d"])
    repo.commit("edit")
    plain = pr_report(repo, desc(tmp_path))
    repo.g("config", "diff.custom.algorithm", "histogram")
    assert pr_report(repo, desc(tmp_path)) == plain


# ---------------------------------------------------------------- major 4: a moved folder keeps the order
def test_a_copy_elsewhere_doesnt_take_the_place_of_a_moved_record(repo):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\n" + D0)
    old = f'[[attestations]]\ncommit = "{sha}"\n' + A1.format(f="critical").replace("new session", "new session, old")
    repo.write("reviews/z-old.toml", [old])
    repo.commit("old review\n\n" + D0)
    repo.write("reviews/y-new.toml", [f'[[attestations]]\ncommit = "{sha}"\n' + A1.format(f="none")])
    repo.commit("new review\n\n" + D0)
    assert part(repo, "f.py", "Findings") == [[[[1, 1]], "F0"]]
    repo.g("mv", "reviews", "records")
    (repo.d / "SIGNOFF.toml").write_text(TOML + '[review]\ndir = "records"\n')
    repo.write("examples/a.toml", [old])  # the same bytes as the older record, added in the same commit
    repo.commit("move the review folder\n\n" + D0)
    assert part(repo, "f.py", "Findings", "AI-Reviewed-by") == [[[[1, 1]], "F0", ["Claude Opus 5 (Anthropic), new session"]]]


# ---------------------------------------------------------------- major 5: conflicting generations of a branch
def test_conflicting_generations_of_a_branch_commit_count_with_the_highest(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("f.py", ["x"])
    repo.commit("f\n\nAI-Generation: G3\nAI-Generation: G0\n")
    code, out = check_pr(repo, desc(tmp_path))
    assert code == 1 and "says G3, above the G0" in out


# ---------------------------------------------------------------- major 6: the attested file, not its copy
def test_a_matching_blob_in_another_file_does_not_give_content_credit(repo):
    repo.write("f", ["1", "2", "3"])
    repo.commit("f\n\n" + D0)
    repo.g("switch", "-qc", "feat")
    repo.write("f", ["1", "2", "three"])
    repo.write("a-copy", ["1", "2", "three"])
    mid = repo.commit("edit and copy")
    blob = repo.g("rev-parse", f"{mid}:f")
    repo.g("rm", "-q", "a-copy")
    repo.write("f", ["1", "2", "drei"])
    repo.commit("edit again")
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "feat", "-m", "Merge #1\n\n" + D0)
    repo.write("a-copy", ["1", "2", "three"])
    repo.write("reviews/r.toml", [f'[[attestations]]\npath = "f"\nblob = "{blob}"\n' + A1.format(f="major")])
    repo.commit("review of f as it was\n\n" + D0)
    assert all(p[1:] == ["A0", "F-"] for p in part(repo, "f", "AI-Review", "Findings"))


# ---------------------------------------------------------------- major 7, 8: records the check repairs or refuses
def test_a_record_file_that_cant_be_read_may_be_deleted(repo, tmp_path):
    repo.write("reviews/bad.toml", ["[[attestations"])
    repo.commit("bad record\n\n" + D0)
    repo.g("switch", "-qc", "fix")
    (repo.d / "reviews/bad.toml").unlink()
    repo.commit("remove it")
    code, out = check_pr(repo, desc(tmp_path))
    assert code == 0, out


def test_a_record_the_change_adds_needs_its_reviewer_also_when_it_covers_no_line(repo, tmp_path):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\n" + D0)
    repo.write("f.py", ["y"])
    repo.commit("replace\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("reviews/r.toml", [f'[[attestations]]\ncommit = "{sha}"\nAI-Review = "A1"\nAI-Review-Findings = "none"'])
    repo.commit("review")
    code, out = check_pr(repo, desc(tmp_path, "Review\n"))
    assert code == 2 and "AI-Reviewed-by is required" in out  # 0.35.1: a configuration error


# ---------------------------------------------------------------- minor 1: a name with \x1e
def test_a_file_name_with_a_record_separator_doesnt_change_the_order(repo):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\n" + D0)
    repo.write("reviews/z-old.toml", [f'[[attestations]]\ncommit = "{sha}"\n' + A1.format(f="critical")])
    repo.write("notes/odd\x1ename.txt", ["x"])
    repo.commit("old review\n\n" + D0)
    repo.write("reviews/y-new.toml", [f'[[attestations]]\ncommit = "{sha}"\n' + A1.format(f="none")])
    repo.commit("new review\n\n" + D0)
    assert part(repo, "f.py", "Findings") == [[[[1, 1]], "F0"]]


# ---------------------------------------------------------------- minor 2: writers check the default branch
def test_correct_and_attest_commit_refuse_a_commit_of_a_feature_branch(repo):
    repo.g("switch", "-qc", "feat")
    repo.write("f.py", ["x"])
    tip = repo.commit("f\n\n" + D0)
    assert repo.cli("correct", tip, "-H", "H1", "--reviewed-by", "Jane")[0] == 2
    assert repo.cli("attest", "--commit", tip, "-a", "A1", "--findings", "none",
                    "--ai-reviewed-by", "Claude Opus 5 (Anthropic), new session")[0] == 2


# ---------------------------------------------------------------- minor 5, 6, 7
def test_a_description_on_standard_input_is_utf8_whatever_the_locale(repo):
    env = {**os.environ, "LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    text = (D0.replace("Jane", "José")).encode("utf-8")
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["b"])
    repo.commit("b")
    r = subprocess.run([sys.executable, "-m", "aisignoff", "check-pr", "--base", "main", "--topic", "pr",
                        "--author", "jose", "--declare-from", "-"], cwd=repo.d, input=text, capture_output=True, env=env)
    report = json.loads(r.stdout.decode("utf-8"))["candidate"]["report"]
    assert report["pull_request"]["Reviewed-by"] == ["José"]


def test_findings_emphasis_and_a_final_point_in_either_order():
    assert findings_value("**Minor**.") == findings_value("**Minor.**") == "minor"


def test_a_model_box_is_read_from_its_own_line():
    body = "- [x] **G3** a\n- [x] **Claude Opus 5**\n(Anthropic)\n- [x] **H1** b\n"
    assert parse_checkboxes(body, "J <j@x>", "c")[0].names == ("Claude Opus 5",)


def test_without_git_history_mode_falls_back_to_the_annotations(tmp_path):
    (tmp_path / "SIGNOFF.toml").write_text(TOML)
    (tmp_path / "f").write_text("x\n")
    r = subprocess.run([sys.executable, "-m", "aisignoff", "report", "--json"], cwd=tmp_path, capture_output=True,
                       text=True, env={"PATH": "/nonexistent", "HOME": str(tmp_path), "AISIGNOFF_NO_CACHE": "1"})
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["mode"] == "static"
