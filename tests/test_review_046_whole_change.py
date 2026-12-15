"""The AI review of a change as a whole (0.46.0, the maintainer's decision on GPT Astra's third finding of the review of
0.45.1): the lowest over the files in which the change lands lines, each file's review the highest of the change's
"self" entries that name it. A file without an entry is A0, and a change that lands no line is A0. One meaning
everywhere: pull_request.AI-Review of report --json (what the check before the merge shows) and badge --commits for
the landed commit. Its reviewers are all those of the entries at that level; its findings the most severe of all."""
import json

from test_review_041_self_blobs import edit
from test_review_042_findings_per_file import repo  # noqa: F401


def attest(r, path, level, findings, who, name):
    r.write(f"reviews/{name}.md", ["report"])
    code, out = r.cli("attest", "--self", "-a", level, "--findings", findings, "--ai-reviewed-by",
                      f"{who}, reviews/{name}.md", "--to", f"reviews/{name}.toml", path)
    assert code == 0, out


def whole(r):
    code, out = r.cli("report", "--json", "--declare-from", r.desc, "--base", "main")
    assert code == 0, out
    pr = json.loads(out)["pull_request"]
    return pr["AI-Review"], pr["AI-Reviewed-by"], pr["AI-Review-Findings"]


def badge(r, tmp_path):
    r.g("checkout", "-q", "main")
    r.g("merge", "-q", "--no-ff", "-m", "Change (#1)\n\n" + (tmp_path / "desc.md").read_text(), "pr")
    code, out = r.cli("badge", "--commits", "--out", str(tmp_path / "badges"))
    assert code == 0, out
    # the base commits are A0: the landed change is the one commit that may have another level
    return json.loads((tmp_path / "badges" / "ai-review.json").read_text())["message"].split(" · ")


def change_two_files(r):
    r.g("checkout", "-q", "-b", "pr")
    edit(r, "a.py", 2, "changed")
    edit(r, "b.py", 1, "changed")
    r.commit("change")


def test_one_file_of_two_reviewed_is_a0_as_a_whole(repo, tmp_path):
    # GPT Astra's summary.py: the badge said "A2 100%" for a change half of which nobody reviewed
    change_two_files(repo)
    attest(repo, "a.py", "A2", "none", "GPT Sol (OpenAI)", "pr")
    repo.commit("review of a.py")
    assert whole(repo) == ("A0", [], "none")
    assert badge(repo, tmp_path) == ["A0 100%"]


def test_a_major_finding_stays_visible_at_partial_a0(repo, tmp_path):
    change_two_files(repo)
    attest(repo, "a.py", "A1", "major", "GPT Terra (OpenAI)", "partial")
    repo.commit("review of a.py")
    assert whole(repo) == ("A0", [], "major")
    code, out = repo.cli("lint", "--declare-from", repo.desc, "--base", "main")
    assert code == 0 and "Pull request AI review: A0 (findings: major)" in out, out


def test_no_self_findings_are_null(repo):
    change_two_files(repo)
    assert whole(repo) == ("A0", [], None)


def test_the_lowest_file_gives_the_level_and_its_reviewers(repo, tmp_path):
    change_two_files(repo)
    attest(repo, "a.py", "A2", "none", "GPT Sol (OpenAI)", "deep")
    attest(repo, "b.py", "A1", "minor", "GPT Terra (OpenAI)", "shallow")
    repo.commit("reviews")
    assert whole(repo) == ("A1", ["GPT Terra (OpenAI), reviews/shallow.md"], "minor")
    assert badge(repo, tmp_path)[1:] == ["A1 33%"]


def test_a_file_reviewed_twice_counts_with_its_highest(repo, tmp_path):
    change_two_files(repo)
    attest(repo, "a.py", "A2", "none", "GPT Sol (OpenAI)", "one")
    attest(repo, "b.py", "A2", "none", "Gemini Pro 3 (Google)", "two")
    attest(repo, "b.py", "A1", "major", "GPT Terra (OpenAI)", "three")
    repo.commit("reviews")
    # every file at A2 at least: the reviewers of the A2 entries, the most severe findings of all
    assert whole(repo) == ("A2", ["GPT Sol (OpenAI), reviews/one.md", "Gemini Pro 3 (Google), reviews/two.md"],
                           "major")
    assert badge(repo, tmp_path)[1:] == ["A2 33%"]


def test_a_change_that_lands_no_line_is_a0(repo, tmp_path):
    repo.g("checkout", "-q", "-b", "pr")
    lines = (repo.d / "a.py").read_text().splitlines()
    repo.write("a.py", lines[:-1])  # only deletes a line
    repo.commit("delete a line")
    attest(repo, "a.py", "A2", "none", "GPT Sol (OpenAI)", "pr")
    repo.commit("review")
    assert whole(repo)[0] == "A0"
    assert badge(repo, tmp_path) == ["A0 100%"]
