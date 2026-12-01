"""The findings of the independent review of 0.26.0 (reviews/2026-12-01-v0.26.0-sol.md): an inline attestation
in the order of reviews, a binary renamed inside or after a merge, the axis of the bot error, model names behind
a tool, successive corrections, legacy commit text, ignored records, a subproject whose name starts with a space,
badge --commits in a shallow clone, writing to a named pipe, stderr that can't be written, and the HTML report
with a file name in another encoding."""
import json
import os
import subprocess
import sys
import threading

from aisignoff.model import _same_model
from test_review_0252 import A2_NONE, levels, repo, run  # noqa: F401
from test_review_018 import DECL, no_ci  # noqa: F401

G1 = DECL.replace("G3", "G1")


# ---------------------------------------------------------------- 1. an inline attestation in the order of reviews
def test_a_later_record_counts_after_an_inline_attestation_of_signoff_toml(repo):
    repo.write("f.txt", ["one"])
    sha = repo.commit("add\n\n" + DECL)
    blob = repo.g("rev-parse", "HEAD:f.txt")
    text = (repo.d / "SIGNOFF.toml").read_text()
    inline = (f'attestations = [{{ path = "f.txt", blob = "{blob}", "AI-Review" = "A1", '
              '"AI-Reviewed-by" = ["First new session"], "AI-Review-Findings" = "none" }]\n')
    (repo.d / "SIGNOFF.toml").write_text(text.replace("[history]", inline + "[history]"))
    repo.commit("record the first review\n\n" + DECL)
    repo.write("reviews/later.toml", [f'[[attestations]]\ncommit = "{sha}"\nAI-Review = "A1"\n'
                                      'AI-Reviewed-by = ["New session"]\nAI-Review-Findings = "critical"'])
    repo.commit("record the later review")
    assert levels(repo, "f.txt") == ["G3 H1 A1 F3"]


# ---------------------------------------------------------------- 2. binary renames and merges
def test_a_binary_renamed_onto_a_name_another_file_had_keeps_its_generation(repo):
    (repo.d / "original.bin").write_bytes(b"\0old")
    repo.commit("start\n\n" + G1)
    repo.g("switch", "-qc", "topic")
    (repo.d / "original.bin").write_bytes(b"\0edited by a person")
    repo.commit("edit\n\n" + G1)
    (repo.d / "other.bin").write_bytes(b"\0generated")
    repo.commit("generate\n\nAI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\n")
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "topic", "-m", "Merge\n\n" + G1)
    assert levels(repo, "original.bin") == ["G1 H1 A0 F-"]
    repo.g("rm", "-q", "other.bin")
    repo.commit("remove\n\n" + G1)
    repo.g("mv", "original.bin", "other.bin")
    repo.commit("move\n\n" + G1)
    assert levels(repo, "other.bin") == ["G1 H1 A0 F-"]


def test_a_binary_renamed_inside_the_merge_takes_the_merges_generation(repo):
    (repo.d / "original.bin").write_bytes(b"\0old")
    repo.commit("start\n\n" + G1)
    repo.g("switch", "-qc", "topic")
    (repo.d / "original.bin").write_bytes(b"\0new")
    repo.commit("generate\n\nAI-Generation: G3\nAssisted-by: Claude Opus (Anthropic)\n")
    repo.g("mv", "original.bin", "renamed.bin")
    repo.commit("rename\n\nAI-Generation: G0\n")
    repo.g("switch", "-q", "main")
    repo.g("merge", "-q", "--no-ff", "topic", "-m", "Merge\n\n" + G1)
    assert levels(repo, "renamed.bin") == ["G1 H1 A0 F-"]  # 0.27.0: the merge declares it


# ---------------------------------------------------------------- 3. the bot error is about the human review
def test_a_landed_bot_commit_without_a_responsible_person_counts_as_declared(repo):
    """0.27.0: no error in history (a bot is recognised by its name: that is checked before the merge)."""
    repo.write("f.txt", ["x"])
    repo.g("add", "-A")
    subprocess.run(["git", "-C", str(repo.d), "commit", "-q", "-m",
                    "Bump (#1)\n\n- [x] **G0** Human\n- [x] **H1** Checked\n- [x] **A0** None\n"], check=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "example[bot]", "GIT_AUTHOR_EMAIL": "bot@example.org"})
    code, out = repo.cli("report", "--tree", "--json")
    node = next(c for c in json.loads(out)["children"] if c["path"] == "f.txt")
    assert node["levels"]["AI-Generation"] == "G0" and node["levels"]["AI-Review"] == "A0"
    assert node["levels"]["Human-Review"] == "H1"


# ---------------------------------------------------------------- 4. model names
def test_a_tool_in_front_of_the_model_doesnt_make_models_the_same():
    assert not _same_model("Cursor (GPT Sol)", ("Cursor (Claude Opus)",))
    assert _same_model("Cursor (Claude Opus)", ("Claude Opus 5.5 (Anthropic)",))


def test_a_reviewer_line_without_a_model_next_to_the_writing_model_isnt_a2(repo, tmp_path):
    repo.g("switch", "-qc", "feature")
    repo.write("f.txt", ["x"])
    repo.commit("x")
    desc = tmp_path / "d.md"
    desc.write_text(DECL.replace("AI-Review: A0", "AI-Review: A2") + "AI-Reviewed-by: Claude Opus 5.5, new session\n"
                    "AI-Reviewed-by: Anthropic, https://example.org/r\nAI-Review-Findings: none\n")
    code, out = repo.cli("lint", "--declare-from", str(desc))
    assert code == 1 and "names only models that wrote it" in out


# ---------------------------------------------------------------- 5, 6. correct
def test_correct_checks_the_declaration_with_the_corrections_it_has(repo):
    repo.write("f.txt", ["x"])
    sha = repo.commit("x\n\nAI-Generation: G0\nHuman-Review: H1\nAI-Review: A0\n")  # no Reviewed-by
    code, out = repo.cli("correct", sha, "-H", "H1", "--reviewed-by", "Human")
    assert code == 0, out
    code, out = repo.cli("correct", sha, "-g", "G1", "--assisted-by", "Claude Opus")
    assert code == 0, out


def test_correct_reads_a_commit_message_in_another_encoding(repo):
    repo.write("f.txt", ["x"])
    repo.g("add", "-A")
    tree, parent = repo.g("write-tree"), repo.g("rev-parse", "HEAD")
    who = b"Dev <d@x> 1700000000 +0000"
    raw = (b"tree %s\nparent %s\nauthor %s\ncommitter %s\n\nx\n\nJ\xfcrgen was here\n"
           % (tree.encode(), parent.encode(), who, who))
    sha = subprocess.run(["git", "-C", str(repo.d), "hash-object", "-t", "commit", "-w", "--stdin"], input=raw,
                         capture_output=True, check=True).stdout.decode().strip()
    repo.g("reset", "-q", "--hard", sha)
    code, out = repo.cli("correct", sha, "-g", "G0", "-H", "H1", "--reviewed-by", "Dev", "-a", "A0")
    assert code == 0 and "Traceback" not in out, out


# ---------------------------------------------------------------- 7, 8. records that git ignores, a subproject's name
def test_attest_refuses_a_record_file_that_git_ignores(repo):
    repo.write("f.txt", ["x"])
    repo.commit("x\n\n" + DECL)
    repo.write(".gitignore", ["reviews/local.toml"])
    repo.commit("ignore\n\n" + DECL)
    code, out = repo.cli("attest", "f.txt", "-a", "A1", "--ai-reviewed-by", "GPT Sol (OpenAI), new session",
                         "--findings", "none", "--to", "reviews/local.toml")
    assert code == 2 and "git ignores" in out and not (repo.d / "reviews" / "local.toml").exists()


def test_an_ignored_dangling_symlink_in_the_review_folder_is_ignored(repo):
    repo.write(".gitignore", ["reviews/local.toml"])
    repo.commit("ignore\n\n" + DECL)
    (repo.d / "reviews").mkdir()
    os.symlink("missing", repo.d / "reviews" / "local.toml")
    code, out = repo.cli("lint")
    assert code == 0, out


def test_records_of_a_subproject_whose_name_starts_with_a_space_are_read(repo):
    sub = repo.d / " sample"
    sub.mkdir()
    (sub / "SIGNOFF.toml").write_text((repo.d / "SIGNOFF.toml").read_text())
    (sub / "f.txt").write_text("x\n")
    sha = repo.commit("sub\n\n" + DECL)
    (sub / "reviews").mkdir()
    (sub / "reviews" / "r.toml").write_text(f'[[attestations]]\ncommit = "{sha}"\nAI-Review = "A1"\n'
                                            'AI-Reviewed-by = ["New session"]\nAI-Review-Findings = "critical"\n')
    repo.commit("record")
    p = subprocess.run([sys.executable, "-m", "aisignoff", "report", "--json"], cwd=sub, capture_output=True,
                       text=True)
    f = next(x for x in json.loads(p.stdout)["files"] if x["path"] == "f.txt")
    assert f["Findings"] == "F3"


# ---------------------------------------------------------------- 9. badge --commits in a shallow clone
def test_badge_commits_stops_in_a_shallow_clone(repo, tmp_path):
    repo.write("f.txt", ["1"])
    repo.commit("one\n\n" + DECL)
    repo.write("f.txt", ["2"])
    repo.commit("two\n\n" + DECL)
    shallow = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{repo.d}", str(shallow)], check=True)
    p = subprocess.run([sys.executable, "-m", "aisignoff", "badge", "--commits", "--out", "out"], cwd=shallow,
                       capture_output=True, text=True)
    assert p.returncode == 2 and "shallow clone" in p.stderr


# ---------------------------------------------------------------- 10, O3, O4: writing
def test_a_badge_written_to_a_named_pipe_goes_through_it(repo):
    out = repo.d / "out"
    out.mkdir()
    fifo = out / "aisignoff-findings.json"
    os.mkfifo(fifo)
    got = []
    reader = threading.Thread(target=lambda: got.append(open(fifo, "rb").read()), daemon=True)
    reader.start()
    code, text = repo.cli("badge", "--out", "out")
    reader.join(10)
    assert code == 0, text
    assert fifo.is_fifo() and got and json.loads(got[0])["schemaVersion"] == 1


def test_stderr_that_cant_be_written_exits_2(repo):
    with open("/dev/full", "w") as full:
        p = subprocess.run([sys.executable, "-m", "aisignoff", "lint", "--declare-from", "missing.md"], cwd=repo.d,
                           stderr=full, stdout=subprocess.DEVNULL)
    assert p.returncode == 2


def test_the_html_report_takes_a_file_name_in_another_encoding(repo):
    (repo.d / os.fsdecode(b"caf\xe9.txt")).write_text("x\n")
    repo.commit("legacy name\n\n" + DECL)
    code, _, err = run(repo, "report", "--html", "report.html", "--with-source")
    assert code == 0, err
    (repo.d / "report.html").read_text(encoding="utf-8")
