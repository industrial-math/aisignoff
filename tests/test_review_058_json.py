"""The JSON that docs/report.md, docs/commands.md and contract 6.3 describe: both kinds of review_entries, the files
without parts, and the stable keys of check-pr (review of 0.56.0)."""
import hashlib
import json

import pytest

from test_review_018 import no_ci  # noqa: F401
from test_reviews_0331 import D0, repo  # noqa: F401
from test_split_checks import CONFIG, DECL, HIST, STATIC, check, proposal

AI = 'AI-Review = "A1"\nAI-Reviewed-by = "Reviewer"\nAI-Review-Findings = "none"'
ENTRY = {"file", "entry", "path", "commit", "blob", "report", "covers_lines"}


def report(repo, *options):
    code, out = repo.cli("report", *options, "--json", "--landed")
    assert code == 0, out
    return json.loads(out)


def test_review_entries_list_human_rows_and_ai_records(repo):
    blob = repo.g("rev-parse", "HEAD:a.py")
    repo.write(CONFIG, [(repo.d / CONFIG).read_text(),
                        f'[[attestations]]\npath = "a.py"\nblob = "{blob}"\nHuman-Review = "H2"\nReviewed-by = "Jane"'])
    repo.write("reviews/one.toml", [f'[[attestations]]\ncommit = "{repo.sha}"\n{AI}',
                                    f'[[attestations]]\npath = "a.py"\nblob = "{blob}"\n{AI}'])
    repo.commit("reviews\n\n" + D0)
    rows = report(repo)["review_entries"]
    assert all(set(row) == ENTRY and type(row["covers_lines"]) is bool for row in rows)
    assert [(row["file"], row["entry"], row["path"], row["commit"], row["blob"]) for row in rows] == [
        (CONFIG, 1, "a.py", None, blob),  # a person's review, counted in its own file
        ("reviews/one.toml", 1, None, repo.sha, None),
        ("reviews/one.toml", 2, "a.py", None, blob)]
    assert "review_entries" not in report(repo, "--tree")


def test_a_file_under_an_override_has_no_parts_in_either_form(repo):
    repo.write("data.csv", ["1"])
    repo.write(CONFIG, [(repo.d / CONFIG).read_text(),
                        '[[annotations]]\npath = "data.csv"\nprecedence = "override"\nAI-Generation = "G1"\n'
                        'Human-Review = "H1"\nAssisted-by = "Model"\nReviewed-by = "Jane"'])
    repo.commit("an override\n\n" + D0)
    files = {f["path"]: f for f in report(repo)["files"]}
    assert "parts" in files["a.py"] and "parts" not in files["data.csv"]
    assert files["data.csv"]["AI-Generation"] == "G1" and files["data.csv"]["errors"] == []
    nodes = {n["path"]: n for n in report(repo, "--tree")["children"]}
    assert "parts" in nodes["a.py"] and "parts" not in nodes["data.csv"]
    assert nodes["data.csv"]["declaration"]["AI-Generation"] == "G1"


@pytest.mark.parametrize("config,body,applies,candidate", [
    (HIST, DECL, True, 0), (STATIC, DECL, False, 0), (HIST, "AI-Generation: G9\n", True, 1)])
def test_the_stable_keys_of_check_pr(tmp_path, monkeypatch, config, body, applies, candidate):
    r = proposal(tmp_path, monkeypatch, config)
    r.write("f.py", ["changed"])
    head = r.commit("change")
    got = check(r, (candidate, 0), body=body)  # asserts that the exit status is Candidate's
    assert got["protection"]["applicable"] is applies
    assert "format" not in got  # not the versioned output of report and diff
    assert (got["base"], got["candidate_commit"], got["topic"]) == (r.g("rev-parse", "main"), head, head)
    assert got["landing_branch"] == "main"
    assert got["description_sha256"] == hashlib.sha256(body.encode()).hexdigest()


def test_a_protected_change_keeps_the_applicability_and_the_exit_status(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write(CONFIG, [HIST, "# a comment"])
    r.commit("change policy")
    assert check(r, (0, 1))["protection"]["applicable"] is True


def test_without_a_comparison_only_the_verdicts_are_there(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write("f.py", ["changed"])
    r.commit("change")
    r.g("switch", "-q", "main")
    r.write("g.py", ["more"])
    r.commit("the target moves\n\n" + DECL)
    r.g("switch", "-q", "topic")
    got = check(r, (1, 2))  # a stale proposal
    assert "applicable" not in got["protection"] and "base" not in got
