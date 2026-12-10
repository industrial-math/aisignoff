"""attest --self after a rename or a deletion (0.43.0, GPT Sol's sixth and Claude Opus's fifth finding of the review of
0.42.0): it also removes, from the record files the branch added, the self entries of files that the change no longer
has or no longer changes, whatever files this call records, and says so. The check before the merge reports such an
entry once."""
import tomllib

from test_review_018 import no_ci  # noqa: F401
from test_review_041_self_blobs import attest, branch, check, edit, repo, review  # noqa: F401


def paths(r, name):
    p = r.d / "reviews" / f"{name}.toml"
    return [e["path"] for e in tomllib.loads(p.read_text())["attestations"]] if p.exists() else None


def test_a_renamed_files_entry_is_removed_by_the_next_round(repo):
    branch(repo)
    repo.write("c.py", ["c"])
    repo.commit("c")
    review(repo, name="r1")
    repo.g("mv", "a.py", "d.py")
    repo.commit("rename")
    code, out = check(repo)
    assert code == 1 and out.count("a.py") == 1 and "doesn't have it" in out, out
    code, out = attest(repo, "d.py", name="r2")
    assert code == 0 and "reviews/r1.toml entry 1" in out and "no longer has or changes" in out, out
    assert paths(repo, "r1") == ["c.py"]
    repo.commit("round 2")
    code, out = check(repo)
    assert code == 0, out


def test_a_file_the_change_no_longer_changes(repo):
    branch(repo)
    repo.write("c.py", ["c"])
    repo.commit("c")
    review(repo, name="r1")
    edit(repo, "a.py", 2, "line 2")  # back to the base's content
    repo.commit("revert a.py")
    code, out = check(repo)
    assert code == 1 and "doesn't change it" in out, out
    code, out = attest(repo, "c.py", name="r2")  # it records another file
    assert code == 0 and "reviews/r1.toml entry 1" in out, out
    assert paths(repo, "r1") == ["c.py"]


def test_a_deleted_files_only_entry_takes_its_record_file_along(repo):
    branch(repo)
    repo.write("c.py", ["c"])
    repo.commit("c")
    review(repo, "c.py", name="r1")
    repo.g("rm", "-q", "c.py")
    repo.commit("delete c.py")
    code, out = attest(repo, name="r2")
    assert code == 0 and "reviews/r1.toml (deleted: it had no other entry)" in out, out
    assert paths(repo, "r1") is None
    repo.commit("round 2")
    assert check(repo)[0] == 0
