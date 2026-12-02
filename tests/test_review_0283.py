"""The findings of the two independent reviews of 0.28.3: an annotation deleted or moved past the gate, a record
removed from SIGNOFF.toml, CRLF files rewritten, a record file added in a commit git reads as a rename, the blame
ignore file read through a link and echoed, a review credited to another file renamed into its path, a correction
judged by today's ranking on the axes it doesn't set, and a stacked branch whose base is in the default branch only
through a merge it doesn't have."""
import json
import os

import pytest

from aisignoff import guide
from test_gate import CATCH_ALL, RANKING  # noqa: F401
from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401

GATE = RANKING + CATCH_ALL
G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Dev\nAI-Review: A0\n"
NO_HISTORY = '''version = 4

[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H1"
AI-Review = "A0"
Reviewed-by = ["Dev"]

[[annotations]]
path = "src/**"
AI-Generation = "G3"
Assisted-by = ["Claude Opus 6 (Anthropic) [effort=high]"]
Human-Review = "H2"
AI-Review = "A0"
Reviewed-by = ["Dev"]
'''


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    return Repo(d)


def text(tmp_path, body):
    p = tmp_path / "d.md"
    p.write_text(body)
    return str(p)


# ---------------------------------------------------------------- 1. deleting or moving an annotation
@pytest.mark.parametrize("how", ["delete", "reorder"])
def test_deleting_or_moving_an_annotation_is_checked_by_the_gate(tmp_path, monkeypatch, how):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    repo = Repo(tmp_path / "r", NO_HISTORY)
    repo.write(".github/aisignoff-gate.toml", [GATE + '\n[[review]]\npath = "src/**"\nmin-human = "H2"\n'])
    repo.write("src/a.py", ["x"])
    repo.commit("base")
    repo.g("switch", "-qc", "pr")
    head, src = NO_HISTORY.split('\n[[annotations]]\npath = "src/**"')
    if how == "delete":
        (repo.d / "SIGNOFF.toml").write_text(head)
    else:  # the "**" annotation last: it wins for src/a.py
        top, star = head.split('\n[[annotations]]\npath = "**"')
        (repo.d / "SIGNOFF.toml").write_text(top + '\n[[annotations]]\npath = "src/**"' + src
                                             + '\n[[annotations]]\npath = "**"' + star)
    repo.commit("tidy")
    code, out = repo.cli("lint", "--declare-from", text(tmp_path, G0), "--base", "main")
    assert code == 1 and "(src/a.py): the gate needs at least H2" in out


# ---------------------------------------------------------------- 1b. removing a record of SIGNOFF.toml
def test_removing_a_correction_that_still_covers_lines_is_refused(repo, tmp_path):
    repo.write("a.py", ["x"])
    sha = repo.commit("code\n\n" + G0)
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nAI-Generation = "G3"\nAssisted-by = ["Claude Opus 5.5 (Anthropic)"]\n')
    repo.commit("correct\n\n" + G0)
    assert repo.cli("lint")[0] == 0
    repo.g("switch", "-qc", "pr")
    (repo.d / "SIGNOFF.toml").write_text(HIST)
    repo.commit("drop the correction")
    code, out = repo.cli("lint", "--declare-from", text(tmp_path, G0), "--base", "main")
    assert code == 1 and "removes SIGNOFF.toml [[commits]] entry 1" in out


# ---------------------------------------------------------------- 2. CRLF files keep their line ends
def test_a_crlf_signoff_toml_keeps_its_line_ends(repo):
    (repo.d / "SIGNOFF.toml").write_bytes(HIST.replace("\n", "\r\n").encode())
    repo.write("a.txt", ["x"])
    repo.commit("crlf\n\n" + DECL)
    code, out = repo.cli("annotate", "a.txt", "-g", "G0", "-H", "H1", "-a", "A0", "--reviewed-by", "Dev",
                         "--precedence", "override")
    assert code == 0, out
    data = (repo.d / "SIGNOFF.toml").read_bytes()
    assert data.startswith(HIST.replace("\n", "\r\n").encode()) and b"\n" not in data.replace(b"\r\n", b"")


def test_a_failed_append_restores_a_crlf_file_byte_for_byte(repo):
    before = HIST.replace("version = 4\n", "version = 4\nattestations = []\n").replace("\n", "\r\n").encode()
    (repo.d / "SIGNOFF.toml").write_bytes(before)
    repo.write("a.py", ["x"])
    repo.commit("crlf\n\n" + DECL)
    code, out = repo.cli("attest", "a.py", "-H", "H2", "--reviewed-by", "Dev")
    assert code == 2 and "left unchanged" in out
    assert (repo.d / "SIGNOFF.toml").read_bytes() == before


def test_a_crlf_agents_md_keeps_its_line_ends(tmp_path):
    path = tmp_path / "AGENTS.md"
    path.write_bytes(b"# Ours\r\n\r\nKeep these.\r\n")
    assert guide.add_pointer(path, create=True) == "added"
    data = path.read_bytes()
    assert data.startswith(b"# Ours\r\n\r\nKeep these.\r\n") and b"\n" not in data.replace(b"\r\n", b"")
    assert guide.add_pointer(path, create=True) is None


# ---------------------------------------------------------------- 3. a record file added in a "rename"
RECORD = ('# The record of an AI review: added once, never edited. It names what was reviewed, by which model, and\n'
          '# the report with its findings. See the documentation of aisignoff for what each key means.\n'
          '[[attestations]]\ncommit = "{sha}"\nAI-Review = "A2"\n'
          'AI-Reviewed-by = ["GPT Sol 6.2 (OpenAI) [effort=high], reviews/{n}.md"]\nAI-Review-Findings = "none"\n')


def test_a_record_file_added_where_git_sees_a_rename_has_landed(repo):
    repo.write("a.py", ["one"])
    first = repo.commit("one\n\n" + DECL)
    repo.write("reviews/one.md", ["report"])
    repo.write("reviews/one.toml", [RECORD.format(sha=first, n="one")])
    repo.commit("review one")
    repo.write("a.py", ["two"])
    second = repo.commit("two\n\n" + DECL)
    os.unlink(repo.d / "reviews/one.toml")  # gc: it covers no line any more
    repo.write("reviews/two.md", ["report"])
    repo.write("reviews/two.toml", [RECORD.format(sha=second, n="two")])
    repo.commit("review two")
    assert "reviews/one.toml\treviews/two.toml" in repo.g("show", "--name-status", "--format=", "-M", "HEAD")
    code, out = repo.cli("lint")
    assert code == 0, out


# ---------------------------------------------------------------- 4. the blame ignore file
def test_a_linked_blame_ignore_file_is_refused_and_never_printed(repo, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("PRIVATE=example-value\n")
    os.symlink(outside, repo.d / ".git-blame-ignore-revs")
    code, out = repo.cli("lint")
    assert code == 2 and "symbolic link" in out and "example-value" not in out


def test_a_blame_ignore_line_that_isnt_a_revision_isnt_repeated(repo):
    repo.write(".git-blame-ignore-revs", ["key = private-value"])
    code, out = repo.cli("lint")
    assert code == 1 and "line 1: the entry is not a commit" in out and "private-value" not in out


def test_the_blame_ignore_setting_names_a_file_of_the_project(repo):
    (repo.d / "SIGNOFF.toml").write_text(HIST.replace("[history]\n", '[history]\nignore-revs-file = "../x"\n'))
    code, out = repo.cli("lint")
    assert code == 2 and "relative path inside the project" in out


# ---------------------------------------------------------------- 5. a review stays with the file it checked
def test_a_review_isnt_credited_to_a_file_renamed_into_its_path(repo):
    repo.write("main.py", ["old solver", "a", "b"])
    repo.write("main_new.py", ["new solver", "c", "d"])
    repo.commit("init\n\n" + DECL)
    code, out = repo.cli("attest", "main.py", "-H", "H3", "--reviewed-by", "Dev")
    assert code == 0, out
    repo.commit("validated")
    repo.g("mv", "main.py", "main_old.py")
    repo.commit("keep the old solver")
    repo.g("mv", "main_new.py", "main.py")
    repo.commit("the new solver becomes main")
    code, out = repo.cli("lint")
    # 0.28.5: no error (records are add-only, so no pull request could clear it), but no credit either
    assert code == 0 and "another file has the name main.py" in out
    code, out = repo.cli("report", "--json")
    files = {f["path"]: f for f in json.loads(out)["files"]}
    assert files["main.py"]["Human-Review"] != "H3"


# ---------------------------------------------------------------- 6. a correction is judged on what it sets
def test_correcting_the_human_review_of_a_commit_by_a_model_no_longer_ranked(repo, tmp_path):
    ranking = GATE.split('[[model]]\nname = "Claude Opus"\nvendor = "Anthropic"\nversion = "5"')
    assert len(ranking) == 2
    # without Claude Opus 5: the commit's writer, Claude Opus 5.5, isn't ranked any more
    rest = ranking[1].split("[[model]]", 1)[1]
    repo.write(".github/aisignoff-gate.toml", [ranking[0] + "[[model]]" + rest])
    repo.write("a.py", ["x"])
    sha = repo.commit("code\n\n" + DECL)
    code, out = repo.cli("correct", sha, "-H", "H2", "--reviewed-by", "Dev")
    assert code == 0, out
    repo.g("switch", "-qc", "pr")
    repo.commit("correct")
    code, out = repo.cli("lint", "--declare-from", text(tmp_path, G0), "--base", "main")
    assert code == 0, out  # the entry at the check before the merge: judged on its human review only
    repo.g("switch", "-q", "main")
    code, out = repo.cli("correct", sha, "-g", "G3", "--assisted-by", "Claude Opus 5.5 (Anthropic)")
    assert code == 2 and "isn't a model of the gate's ranking" in out  # what it sets is still judged


# ---------------------------------------------------------------- 7. a stacked branch after its parent merged
def test_a_base_in_the_default_branch_only_through_a_missing_merge_fails(repo, tmp_path):
    repo.g("switch", "-qc", "a")
    repo.write("a.py", ["a"])
    repo.commit("a")
    repo.g("switch", "-qc", "b")
    repo.write("b.py", ["b"])
    repo.commit("b")
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "-m", "Merge a\n\n" + DECL, "a")
    repo.g("switch", "-q", "b")
    code, out = repo.cli("lint", "--declare-from", text(tmp_path, ""), "--base", "main")
    assert code == 1 and "only through a merge that HEAD doesn't have" in out
