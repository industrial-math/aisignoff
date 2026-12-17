"""An exact folder move carries the recording date, and is the only move of a review folder that passes."""

import pytest

from pr_check import check_pr, pr_report
from test_review_018 import Repo, no_ci  # noqa: F401
from test_review_032 import A1, D0, TOML, part


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    r = Repo(root, TOML)
    r.write("f", ["first"])
    r.commit("base\n\n" + D0)
    r.g("switch", "-qc", "change")
    r.write("f", ["first", "second"])
    r.commit("edit")
    code, out = r.cli("attest", "--self", "f", "-a", "A1", "--ai-reviewed-by", "Reviewer",
                      "--findings", "major", "--to", "reviews/r.toml")
    assert code == 0, out
    r.write("reviews/evidence/sample.txt", ["evidence"])
    r.commit("review")
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--no-ff", "-m", "Change (#1)\n\n" + D0, "change")
    return r


def settings(r, folder):
    (r.d / "SIGNOFF.toml").write_text(TOML + f'[review]\ndir = "{folder}"\n')


def check(r, tmp_path, **given):
    desc = tmp_path / "desc"
    desc.write_text(D0)
    return check_pr(r, desc, **given)


def report(r, tmp_path):
    desc = tmp_path / "desc"
    desc.write_text(D0)
    return pr_report(r, desc)


def test_self_writer_refuses_moved_landed_record_without_writing(repo, tmp_path):
    repo.g("switch", "-qc", "maintenance")
    repo.g("mv", "reviews", "checks")
    settings(repo, "checks")
    repo.commit("move")
    record = (repo.d / "checks/r.toml").read_bytes()
    code, out = repo.cli("attest", "--self", "-a", "A1", "--ai-reviewed-by", "Reviewer", "--findings", "none")
    assert code == 1 and "--self refuses" in out and "[review] dir" in out, out
    assert (repo.d / "checks/r.toml").read_bytes() == record
    assert repo.g("status", "--porcelain") == ""
    code, out = check(repo, tmp_path)
    assert code == 0, out
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "Preview", "maintenance")
    code, out = check(repo, tmp_path, preview="maintenance")
    assert code == 0, out
    assert part(repo, "f", "AI-Review", "Findings")[-1] == [[[2, 2]], "A1", "F2"]


@pytest.mark.parametrize("kind", ["rename", "mode", "split", "prepopulated", "overlap", "mixed"])
def test_only_exact_moves_pass(repo, tmp_path, kind):
    if kind == "prepopulated":
        repo.write("checks/another.txt", ["already here"])
        repo.commit("populate destination\n\n" + D0)
    repo.g("switch", "-qc", "maintenance")
    if kind == "overlap":
        settings(repo, "reviews/evidence")
    elif kind == "prepopulated":
        repo.g("mv", "reviews/r.toml", "checks/r.toml")
        settings(repo, "checks")
    else:
        repo.g("mv", "reviews", "checks")
        if kind == "rename":
            repo.g("mv", "checks/r.toml", "checks/other.toml")
        if kind == "mode":
            (repo.d / "checks/r.toml").chmod(0o755)
        if kind == "split":
            repo.commit("move files before changing the setting")
        if kind == "mixed":
            repo.write("other", ["unrelated"])
        settings(repo, "checks")
    repo.commit("reconfigure")
    code, out = check(repo, tmp_path)
    if kind == "mixed":  # an exact move may come with other changes since 0.61.0
        assert code == 0, out
        return
    expected = {"prepopulated": "already contains tracked files", "overlap": "folders overlap"}
    assert code == 1 and expected.get(kind, "must carry every file at its same relative path") in out, out
    if kind == "split":
        repo.g("switch", "-q", "--detach", "main")
        repo.g("merge", "-q", "--no-ff", "-m", "Preview", "maintenance")
        code, out = check(repo, tmp_path, preview="maintenance")
        assert code == 1 and "same relative path" in out, out


def test_non_exact_move_records_self_anew_after_reset(repo):
    old = repo.g("rev-parse", "HEAD")
    repo.g("mv", "reviews", "checks")
    repo.g("mv", "checks/r.toml", "checks/new.toml")
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{old}"\n[review]\ndir = "checks"\n')
    repo.write("f", ["first", "second", "third"])
    repo.commit("non-exact move and new line, committed directly\n\n" + D0)
    assert part(repo, "f", "AI-Review", "Findings") == [[[[1, 1]], "A0", "F-"], [[[2, 2]], "A0", "F-"], [[[3, 3]], "A1", "F2"]]


def test_moving_subfolder_evidence_to_the_top_records_it_anew(repo):
    repo.write("reviews/evidence/draft.toml", ['[[attestations]]\ncommit = "self"\npath = "f"\n' + A1.format(f="critical")])
    repo.commit("draft stored as evidence\n\n" + D0)
    repo.g("mv", "reviews", "checks")
    repo.g("mv", "checks/evidence/draft.toml", "checks/draft.toml")
    settings(repo, "checks")
    repo.write("f", ["first", "second", "third"])
    repo.commit("activate draft, committed directly\n\n" + D0)
    assert part(repo, "f", "AI-Review", "Findings")[-1] == [[[3, 3]], "A1", "F3"]


def test_disable_then_enable_an_empty_folder(repo, tmp_path):
    repo.g("switch", "-qc", "disable")
    settings(repo, "")
    repo.commit("disable")
    code, out = check(repo, tmp_path)
    assert code == 0, out
    assert part(repo, "f", "AI-Review", "Findings") == [[[[1, 1]], "A0", "F-"], [[[2, 2]], "A0", "F-"]]
    code, out = repo.cli("attest", "--self", "-a", "A1", "--ai-reviewed-by", "Reviewer", "--findings", "none")
    assert code == 1 and "--self refuses" in out, out
    repo.g("switch", "-q", "main")
    repo.g("merge", "--ff-only", "disable")
    repo.g("switch", "-qc", "enable")
    settings(repo, "reviews")
    repo.commit("re-enable over old files")
    code, out = check(repo, tmp_path)
    assert code == 1 and "already contains tracked files" in out, out
    settings(repo, "checks")
    repo.commit("use an empty folder")
    code, out = check(repo, tmp_path)
    assert code == 0, out
    repo.write("f", ["mixed"])
    repo.commit("unrelated edit")
    code, out = check(repo, tmp_path)
    assert code == 0, out


def test_enabling_history_needs_an_empty_folder(repo, tmp_path):
    static = TOML[:TOML.index("[history]")] + 'AI-Review = "A0"\n'
    (repo.d / "SIGNOFF.toml").write_text(static)
    repo.commit("static\n\n" + D0)
    repo.g("switch", "-qc", "enable")
    settings(repo, "reviews")
    repo.commit("activate history and old records")
    code, out = check(repo, tmp_path)
    assert code == 1 and "already contains tracked files" in out, out
    settings(repo, "checks")
    repo.commit("use empty folder")
    code, out = check(repo, tmp_path)
    assert code == 0, out
    repo.write("f", ["unrelated edit"])
    repo.commit("unrelated edit")
    code, out = check(repo, tmp_path)
    assert code == 0, out


def test_add_only_protects_the_current_base_folder_on_branch_and_preview(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    draft = (repo.d / "reviews/r.toml").read_text() + "# a different but readable record\n"
    repo.write("checks/r.toml", [draft])
    repo.commit("add a file in a path that was free at the branch start")
    repo.g("switch", "-q", "main")
    repo.g("mv", "reviews", "checks")
    settings(repo, "checks")
    repo.commit("move reviews here\n\n" + D0)
    repo.g("switch", "-q", "pr")
    code, out = check(repo, tmp_path)
    assert code == 1 and "target moved" in out, out
    repo.g("merge", "-q", "--no-ff", "-X", "ours", "-m", "sync", "main")
    code, out = check(repo, tmp_path)
    assert code == 1 and "the change modifies checks/r.toml: the review folder (checks/)" in out, out
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "Preview", "pr")
    code, out = check(repo, tmp_path, preview="pr")
    assert code == 1 and "the change modifies checks/r.toml: the review folder (checks/)" in out, out


def test_a_stale_branch_does_not_exempt_additions_in_the_old_folder(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("reviews/new.md", ["this would have been review-only before main moved the folder"])
    repo.commit("add to the old folder")
    repo.g("switch", "-q", "main")
    repo.g("mv", "reviews", "checks")
    settings(repo, "checks")
    repo.commit("move reviews\n\n" + D0)
    desc = tmp_path / "desc"
    desc.write_text("")
    repo.g("switch", "-q", "pr")
    code, out = check_pr(repo, str(desc))
    assert code == 1 and "target moved" in out, out
    repo.g("-c", "merge.directoryRenames=false", "merge", "-q", "--no-ff", "-m", "sync", "main")
    code, out = check_pr(repo, str(desc))
    assert code == 1 and "the pull request description: it declares nothing" in out, out
