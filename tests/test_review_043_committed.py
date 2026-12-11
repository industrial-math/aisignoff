"""What isn't committed (0.43.0, GPT Sol's seventh finding of the review of 0.42.0): the check before the merge reads
the record files of the review folder from the commits, as it reads content (contract 4.4.3): a record file that is
untracked, or a change of one that isn't committed, doesn't count, and a note says so. attest --self refuses a file it
records when the index or the work tree differs from HEAD, each compared on its own."""
from test_review_018 import no_ci  # noqa: F401
from test_review_041_self_blobs import attest, branch, check, edit, repo, review  # noqa: F401


def test_an_untracked_record_file_doesnt_count(repo):
    branch(repo)
    repo.write("reviews/pr.md", ["report"])
    repo.commit("report")
    code, out = attest(repo, findings="major")
    assert code == 0, out
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    assert '"AI-Review": "A0"' in out and '"AI-Review": "A2"' not in out, out
    code, out = check(repo)
    assert "reviews/pr.toml isn't committed" in out and "its entries don't count" in out, out
    repo.commit("the review")
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    assert '"AI-Review": "A2"' in out, out


def test_an_uncommitted_change_of_a_record_file_doesnt_count(repo):
    branch(repo)
    review(repo, findings="minor")
    text = (repo.d / "reviews" / "pr.toml").read_text()
    (repo.d / "reviews" / "pr.toml").write_text(text.replace('"minor"', '"none"'))
    code, out = check(repo)
    assert code == 0 and "reviews/pr.toml has changes that aren't committed" in out, out
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    assert '"AI-Review-Findings": "minor"' in out, out
    # deleted in the work tree only: still the committed record
    (repo.d / "reviews" / "pr.toml").unlink()
    code, out = repo.cli("report", "--json", "--declare-from", repo.desc, "--base", "main")
    assert '"AI-Review-Findings": "minor"' in out, out


def test_attest_self_refuses_a_file_staged_with_other_bytes(repo):
    branch(repo)
    head = (repo.d / "a.py").read_text()
    edit(repo, "a.py", 3, "staged only")
    repo.g("add", "a.py")
    (repo.d / "a.py").write_text(head)  # the work tree is HEAD's again; the index isn't
    code, out = attest(repo)
    assert code == 2 and "a.py isn't committed as it is" in out, out
