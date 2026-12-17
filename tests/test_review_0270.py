"""The findings of the independent review of the whole codebase at 0.27.0 (reviews/2026-12-01-v0.27.0-astra.md):
the agents file markers, a new record file by the writing model, the HTML report and symlinked folders, the
default branch, personal excludes, annotating a symlink, lines waiting for their pull request, the file-level
findings in JSON, correcting conflicting trailers, a deletion-only branch commit, a mode-only commit, a record
file whose name git quotes, and the HTML hint of a deletion."""
import json
import os
import subprocess
import sys

from aisignoff import guide
from aisignoff.visualize import _source
from test_review_0252 import levels, repo, run  # noqa: F401
from test_review_018 import DECL, no_ci  # noqa: F401

G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Dev\nAI-Review: A0\n"


# ---------------------------------------------------------------- 1. the markers of the agents file
def test_a_marker_mentioned_in_the_text_keeps_the_projects_rules(tmp_path):
    path = tmp_path / "AGENTS.md"
    path.write_text("# Local\nThe section starts with `<!-- aisignoff:begin -->`.\n\nKeep this rule.\n")
    guide.add_pointer(path, create=True)
    guide.add_pointer(path, create=True)
    text = path.read_text()
    assert "Keep this rule." in text and text.count("<!-- aisignoff:end -->") == 1


# ---------------------------------------------------------------- 2. a new record file by the writing model
def test_a_new_record_file_by_the_writing_model_isnt_a2(repo, tmp_path):
    repo.write("f.py", ["x"])
    sha = repo.commit("add\n\n" + DECL)  # Assisted-by: Claude Opus 5.5 (Anthropic)
    repo.g("switch", "-qc", "review")
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/r.toml", [f'[[attestations]]\ncommit = "{sha}"\nAI-Review = "A2"\n'
                                  'AI-Reviewed-by = ["Claude Opus 5.5 (Anthropic)"]\nAI-Review-Report = "reviews/r.md"\n'
                                  'AI-Review-Findings = "none"'])
    repo.commit("review")
    code, out = repo.pr_check("review", "", tmp_path)
    assert code == 1 and "names only models that wrote it" in out


# ---------------------------------------------------------------- 3. symlinked folders in the HTML report
def test_the_source_of_a_file_below_a_symlinked_folder_isnt_read(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret\n")
    root = tmp_path / "root"
    root.mkdir()
    os.symlink(outside, root / "dir")
    assert _source(root, "dir/secret.txt") == (None, "symlink")


# ---------------------------------------------------------------- 5. the default branch
def test_a_local_branch_named_master_isnt_the_default_branch_origin_names(repo, tmp_path):
    toml = (repo.d / "SIGNOFF.toml").read_text().replace('default-branch = "main"\n', "")
    (repo.d / "SIGNOFF.toml").write_text(toml)  # no setting: the default branch is the one origin names
    repo.write("f.py", ["a"])
    repo.commit("base\n\n" + G0)
    repo.g("update-ref", "refs/remotes/origin/main", "HEAD")
    repo.g("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    repo.g("switch", "-qc", "master")
    repo.write("f.py", ["a", "b"])
    repo.commit("feature\n\nAI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\n")
    desc = tmp_path / "d.md"
    desc.write_text(G0)
    code, out = repo.cli("lint", "--declare-from", str(desc))
    assert code == 1 and "above the G0 of the pull request" in out


# ---------------------------------------------------------------- 6. personal excludes
def test_a_personal_excludes_file_doesnt_hide_a_file(repo, tmp_path):
    repo.write("SIGNOFF.toml", ["version = 4"])
    repo.commit("plain")
    repo.write("local.txt", ["x"])
    excludes = tmp_path / "excludes"
    excludes.write_text("local.txt\n")
    config = tmp_path / "gitconfig"
    config.write_text(f"[core]\n\texcludesFile = {excludes}\n")
    code, out, _ = run(repo, "lint", env={"GIT_CONFIG_GLOBAL": str(config)})
    assert code == 1 and "local.txt" in out.decode()


# ---------------------------------------------------------------- 7. annotating a symlink
def test_annotating_a_symlink_to_the_root_declares_only_the_symlink(repo, monkeypatch):
    monkeypatch.chdir(repo.d)
    os.symlink(".", repo.d / "back")
    code, out = repo.cli("annotate", "back", "-g", "G3", "-H", "H1", "--assisted-by", "Claude Opus",
                         "--reviewed-by", "Lee")
    assert code == 0, out
    assert 'path = "back"' in (repo.d / "SIGNOFF.toml").read_text()


# ---------------------------------------------------------------- 8. lines waiting for their pull request
def test_a_feature_waiting_for_its_description_fails_nothing(repo):
    repo.write("SIGNOFF.toml", ['version = 4', '[history]', 'enabled = true', 'default-branch = "main"'])
    repo.commit("config\n\n" + G0)
    repo.g("switch", "-qc", "feature")
    repo.write("new", ["new line"])
    repo.commit("no trailers")
    code, out = repo.cli("lint")
    assert code == 0, out


# ---------------------------------------------------------------- 9. the file-level findings in JSON
def test_the_file_level_findings_are_those_of_the_largest_part(repo):
    repo.write("f.py", ["keep", "more"])
    repo.write("reviews/base.toml", ['[[attestations]]\ncommit = "self"\nAI-Review = "A1"\n'
                                     'AI-Reviewed-by = "GPT Sol (OpenAI)"\nAI-Review-Findings = "critical"'])
    repo.commit("base\n\n" + G0)
    repo.write("f.py", ["keep", "more", "new"])
    repo.commit("missing reviewer\n\n" + G0.replace("A0", "A2"))
    code, out = repo.cli("report", "--json")
    f = next(x for x in json.loads(out)["files"] if x["path"] == "f.py")
    assert f["Findings"] == "F3" and f["AI-Review-Findings"] == "critical"


# ---------------------------------------------------------------- 12. correcting conflicting trailers
def test_a_correction_of_the_conflicting_axis_settles_it(repo):
    repo.write("f.py", ["x"])
    repo.commit("conflict\n\nAI-Generation: G0\nHuman-Review: H0\nHuman-Review: H2\nReviewed-by: Lee\nAI-Review: A0\n")
    assert repo.cli("lint")[0] == 1
    code, out = repo.cli("correct", "HEAD", "-H", "H2", "--reviewed-by", "Lee")
    assert code == 0, out
    assert repo.cli("lint")[0] == 0


# ---------------------------------------------------------------- 14. a deletion-only branch commit
def test_a_deletion_by_a_higher_generation_fails_the_check(repo, tmp_path):
    repo.write("f.py", ["keep", "drop"])
    repo.commit("base\n\n" + G0)
    repo.g("switch", "-qc", "feature")
    repo.write("f.py", ["keep"])
    repo.commit("delete\n\nAI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\n")
    desc = tmp_path / "d.md"
    desc.write_text(G0)
    code, out = repo.cli("lint", "--declare-from", str(desc))
    assert code == 1 and "says G3, above the G0 of the pull request" in out


# ---------------------------------------------------------------- 15. a mode-only commit
def test_changing_only_the_mode_of_an_empty_file_keeps_its_owner(repo):
    (repo.d / "empty").write_text("")
    repo.commit("empty\n\nAI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\nHuman-Review: H1\n"
                "Reviewed-by: Dev\nAI-Review: A0\n")
    os.chmod(repo.d / "empty", 0o755)
    repo.commit("mode\n\n" + G0)
    assert levels(repo, "empty")[0].startswith("G3")


# ---------------------------------------------------------------- 16. a record file whose name git quotes
def test_a_landed_record_file_with_a_quote_in_its_name(repo, tmp_path):
    repo.write("f.py", ["x"])
    sha = repo.commit("add\n\n" + DECL)
    repo.g("switch", "-qc", "review")
    repo.write("reviews/r.md", ["report"])
    repo.write('reviews/a"b.toml', [f'[[attestations]]\ncommit = "{sha}"\nAI-Review = "A2"\n'
                                    'AI-Reviewed-by = ["GPT Sol (OpenAI)"]\nAI-Review-Report = "reviews/r.md"\nAI-Review-Findings = "none"'])
    repo.commit("review")
    assert repo.pr_check("review", "", tmp_path)[0] == 0
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "review", "-m", "Merge review")
    code, out = repo.cli("lint")
    assert code == 0, out


# ---------------------------------------------------------------- 17. the HTML hint of a deletion
def test_the_report_counts_a_deletion_as_a_change(repo):
    repo.write("f.py", ["one", "two"])
    repo.commit("add\n\n" + DECL)
    repo.write("f.py", ["one"])
    code, _, err = run(repo, "report", "--html", "r.html", "--with-source", "--since", "HEAD")
    assert code == 0, err
    html = (repo.d / "r.html").read_text()
    assert "const edited = changed.size || n.added || n.removed" in html
