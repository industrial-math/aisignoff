"""0.38.0, the review of 0.37.0 for 1.0 (interface 4 and 5): diff declares generation and human review only, options
that would do nothing are usage errors, and the root of report --tree --json has the name "."."""
import json

import pytest

from test_reviews_0331 import D0, desc, repo  # noqa: F401

STATIC = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
          'Reviewed-by = "Jane"\nAI-Review = "A2"\nAI-Reviewed-by = "GPT Sol 6 (OpenAI), reviews/r.md"\n'
          'AI-Review-Findings = "minor"\n')


# ---------------------------------------------------------------- diff
@pytest.mark.parametrize("option", [["-a", "A0"], ["--ai", "A2"], ["--ai-reviewed-by", "GPT Sol 6 (OpenAI)"]])
def test_diff_has_no_ai_review_options(repo, option):
    code, out = repo.cli("diff", "HEAD", "-g", "G0", "-H", "H1", "--reviewed-by", "Jane", *option)
    assert code == 2 and "unrecognized arguments" in out, out


def test_diff_keeps_the_generation_and_human_review_options(repo):
    repo.write("b.py", ["b"])
    code, out = repo.cli("diff", "HEAD", "--json", "-g", "G2", "--assisted-by", "M", "-H", "H1",
                         "--reviewed-by", "Jane")
    assert code == 0, out
    added = json.loads(out)["total"]["levels_added"]
    assert added["AI-Generation"] == {"G2": 1} and added["Human-Review"] == {"H1": 1}, added


def test_in_static_mode_the_ai_review_of_a_changed_line_is_the_annotations(tmp_path):
    from test_review_018 import Repo
    (tmp_path / "s").mkdir()
    r = Repo(tmp_path / "s", STATIC)
    r.write("b.py", ["b"])
    code, out = r.cli("diff", "HEAD", "--json", "-g", "G2", "--assisted-by", "M", "-H", "H1", "--reviewed-by", "Jane")
    assert code == 0, out
    added = json.loads(out)["total"]["levels_added"]
    assert added["AI-Generation"] == {"G2": 1} and added["AI-Review"] == {"A2": 1}, added


def test_diff_files_with_depth_is_a_usage_error(repo):
    code, out = repo.cli("diff", "HEAD", "--files", "--depth", "3")
    assert code == 2 and "--depth" in out, out
    assert repo.cli("diff", "HEAD", "--files")[0] == 0
    assert repo.cli("diff", "HEAD", "--depth", "3")[0] == 0


# ---------------------------------------------------------------- report
@pytest.mark.parametrize("args,what", [
    (["report", "--title", "x"], "--title"),
    (["report", "--json", "--title", "x"], "--title"),
    (["report", "--json", "--files"], "--files"),
])
def test_report_options_that_would_do_nothing_are_usage_errors(repo, args, what):
    code, out = repo.cli(*args)
    assert code == 2 and what in out, out


def test_report_options_that_do_something_still_work(repo, tmp_path):
    assert repo.cli("report", "--files")[0] == 0
    assert repo.cli("report", "--tree", "--json", "--files")[0] == 0
    assert repo.cli("report", "--html", str(tmp_path / "r.html"), "--title", "x")[0] == 0


def test_the_root_of_the_tree_json_is_named_dot(repo, tmp_path, monkeypatch):
    for name in ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_SERVER_URL"):   # CI's: the page would take its title from them
        monkeypatch.delenv(name, raising=False)
    code, out = repo.cli("report", "--tree", "--json")
    assert code == 0 and json.loads(out)["name"] == ".", out
    html = tmp_path / "r.html"
    assert repo.cli("report", "--html", str(html))[0] == 0
    assert '"title":"r"' in html.read_text(encoding="utf-8")  # the page still names the folder
