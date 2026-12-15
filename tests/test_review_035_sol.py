"""The findings of the GPT Sol review of 0.35.0."""
import json
import subprocess

import pytest

from test_gate import RANKING
from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n"
OPUS = "Claude Opus 6 (Anthropic) [effort=high], new session"
GATE = RANKING + '''
[[develop]]
path = "**"
min-tier = 0

[[review]]
path = "**"
min-tier = 0

[[review]]
path = "src/**"
min-ai = "A1"
min-human = "H1"
min-tier = 3
'''


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write(".github/aisignoff-gate.toml", [GATE])
    r.write("a.py", ["a"])
    r.sha = r.commit("init\n\n" + D0)
    return r


def desc(tmp_path, text=D0, name="d.md"):
    d = tmp_path / name
    d.write_text(text)
    return str(d)


def lines(repo, path):
    code, out = repo.cli("report", "--json")
    f = next(x for x in json.loads(out)["files"] if x["path"] == path)
    return [(p["AI-Review"], p["Findings"]) for p in f["parts"]]


def test_a_change_cant_name_another_default_branch(repo, tmp_path):
    repo.g("branch", "stable")
    repo.write("c.py", ["main moves on"])
    repo.commit("c\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    repo.write("src/new.py", ["x"])
    (repo.d / "SIGNOFF.toml").write_text(TOML + 'default-branch = "stable"\n')
    repo.commit("pr")
    # GitHub's merge preview: a detached merge of the pull request into main, checked against main and the independent topic
    repo.g("switch", "-q", "--detach", "main")
    repo.g("merge", "-q", "--no-ff", "pr", "-m", "preview")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main", "--preview-topic", "pr")
    assert code == 1, out


def test_reordering_annotations_that_uncovers_an_override_is_protected(repo, tmp_path):
    over = '\n[[annotations]]\npath = "a.py"\nprecedence = "override"\nAI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Jane"\n'
    plain = '\n[[annotations]]\npath = "a.py"\nAI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Jane"\n'
    (repo.d / "SIGNOFF.toml").write_text(TOML + over + plain)
    repo.commit("both\n\n" + D0)
    repo.g("switch", "-qc", "pr")
    (repo.d / "SIGNOFF.toml").write_text(TOML + plain + over)
    repo.commit("swap")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and 'precedence = "override"' in out


def test_a_hash_is_never_a_tag(repo):
    repo.write("f.py", ["x"])
    f = repo.commit("f\n\n" + D0.replace("G0", "G3\nAssisted-by: Claude Opus 6 (Anthropic) [effort=high]"))
    repo.write("f.py", ["X"])
    fmt = repo.commit("format")
    repo.g("tag", "abcdef0", fmt)
    repo.write(".git-blame-ignore-revs", ["abcdef0"])
    repo.commit("revs\n\n" + D0)
    code, out = repo.cli("lint")
    # a full hash is required (0.36), and the hint never names the commit of the tag
    assert code == 2 and "abcdef0 is abbreviated" in out and fmt not in out, out


def test_a_correction_follows_the_file_through_a_rename(repo, tmp_path):
    repo.write("old/a.py", ["x"])
    sha = repo.commit("a\n\n" + D0)
    (repo.d / "src").mkdir()
    repo.g("mv", "old/a.py", "src/a.py")
    repo.commit("move\n\n" + D0)
    repo.write("old/a.py", ["another"])
    repo.commit("another\n\n" + D0)
    repo.g("switch", "-qc", "correct")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H0"\nReviewed-by = "Jane"\n')
    repo.commit("correct")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 1 and "H1" in out, out  # judged with the rules of src/, where the file is now


def test_a_self_check_gives_no_tier(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("src/s.py", ["x"])
    repo.commit("add s")
    blob = repo.g("rev-parse", "HEAD:src/s.py")
    repo.write("reviews/self.toml", ['[[attestations]]', 'commit = "self"', 'path = "src/s.py"',
                                     f'blob = "{blob}"', 'AI-Review = "A1"', 'AI-Reviewed-by = '
                                     '["Claude Opus 6 (Anthropic) [effort=high], self-check", '
                                     '"Claude Sonnet 6 (Anthropic), new session"]', 'AI-Review-Findings = "none"'])
    repo.commit("record the review")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D0), "--base", "main")
    assert code == 1 and "tier" in out, out


def test_pr_body_names_the_version_that_wrote(tmp_path):
    from aisignoff import prbody
    out, _ = prbody.with_models("- [ ] **G3** x\n- [ ] **Test Model 5** (Lab) [effort=]\n- [ ] **H1** x\n",
                                ["Test Model 5.5 (Lab)"], None)
    assert "**Test Model 5.5** (Lab)" in out


def test_models_of_two_vendors_with_one_name_stay_apart():
    from aisignoff.gate import merge, parse
    text = RANKING + '\n[[model]]\nname = "Twin"\nvendor = "A"\nversion = "1"\ntier = 1\n\n[[model]]\nname = "Twin"\nvendor = "B"\nversion = "1"\ntier = 3\n'
    g = merge(None, parse(text + '\n[[develop]]\npath = "**"\nmin-tier = 0\n\n[[review]]\npath = "**"\nmin-tier = 0\n', "t")[0])
    assert sorted(m.vendor for m in g.models if m.name == "Twin") == ["A", "B"]


def test_attest_never_replaces_a_record_file(repo):
    repo.write("reviews/r.toml", ["# someone else's review"])
    code, out = repo.cli("attest", "--commit", repo.sha, "-a", "A1", "--findings", "none", "--ai-reviewed-by", OPUS,
                         "--to", "reviews/r.toml")
    assert code == 2 and (repo.d / "reviews/r.toml").read_text() == "# someone else's review\n"


def test_a_cache_changed_since_it_was_written_is_no_cache(repo, monkeypatch):
    import gzip
    monkeypatch.delenv("AISIGNOFF_NO_CACHE")
    repo.write("f.py", ["x", "y"])
    repo.commit("f\n\n" + D0)
    assert repo.cli("lint")[0] == 0
    for f in (repo.d / ".git" / "aisignoff").glob("*.json.gz"):
        data = json.loads(gzip.decompress(f.read_bytes()))
        data["shas"] = [s[:-1] + ("0" if s[-1] != "0" else "1") for s in data["shas"]]
        f.write_bytes(gzip.compress(json.dumps(data).encode()))
    plain = subprocess.run(["true"])
    code, out = repo.cli("lint")
    assert code == 0, out


def test_the_badges_workflow_checks_the_description():
    from pathlib import Path
    text = (Path(__file__).parents[1] / "examples/workflows/signoff-badges.yml").read_text()
    assert "--declare-from" in text and "edited" in text


def test_diff_json_names_an_invalid_findings_line(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["x"])
    repo.commit("b")
    text = D0.replace("AI-Review: A0", f"AI-Review: A1\nAI-Reviewed-by: {OPUS}\nAI-Review-Findings: typo")
    code, out = repo.cli("diff", "main", "--json", "--declare-from", desc(tmp_path, text))
    assert any("typo" in p or "Findings" in p for p in json.loads(out)["problems"]), out


def test_a_bot_pull_request_names_its_responsible_persons_login(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["x"])
    repo.commit("b")
    text = D0.replace("Reviewed-by: Jane", "Reviewed-by: Joanne") + "Responsible person: @ann\n"
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, text), "--author", "example[bot]")
    assert code == 1 and "@ann" in out


def test_annotate_isnt_held_to_min_ai(repo):
    repo.write("src/s.py", ["x"])
    repo.commit("s\n\n" + D0)
    code, out = repo.cli("annotate", "src/", "-g", "G0", "-H", "H1", "--reviewed-by", "Jane")
    assert code == 0, out


def test_a_lone_carriage_return_breaks_no_line(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("b.py", ["x"])
    repo.commit("b")
    d = tmp_path / "cr.md"
    d.write_bytes(b"PR\rAI-Generation: G0\rHuman-Review: H1\rReviewed-by: Jane\rAI-Review: A0\r")
    code, out = repo.cli("lint", "--declare-from", str(d), "--base", "main")
    assert code == 1, out


def test_a_key_after_a_closing_comment_isnt_at_the_start(repo):
    repo.write("f.py", ["x"])
    repo.commit("f\n\n<!-- a comment\n-->AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n")
    assert repo.cli("lint")[0] == 1


def test_report_files_of_static_mode_says_so(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "s").mkdir()
    r = Repo(tmp_path / "s", 'version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
                            'Reviewed-by = "J"\nAI-Review = "A0"\n')
    r.write("a.py", ["a"])
    r.commit("a")
    assert "self-declared" in r.cli("report", "--files")[1]


def test_init_never_writes_through_a_dangling_link(tmp_path):
    from aisignoff.cli import main
    (tmp_path / "SIGNOFF.toml").symlink_to(tmp_path.parent / "outside-signoff.toml")
    assert main(["--root", str(tmp_path), "init", "--no-agents-md"]) == 2
    assert not (tmp_path.parent / "outside-signoff.toml").exists()


def test_a_bom_in_signoff_toml_keeps_the_places_of_moved_records(repo):
    # 0.35.1: the history of [review] dir is read past a byte order mark (a regression test; the corpus pins the move)
    (repo.d / "SIGNOFF.toml").write_bytes(b"\xef\xbb\xbf" + TOML.encode())
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\n" + D0)
    rec = '[[attestations]]\ncommit = "{s}"\nAI-Review = "A2"\nAI-Reviewed-by = "{by}"\nAI-Review-Findings = "{f}"'
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/z-older.toml", [rec.format(s=sha, by="GPT Sol 6.2 (OpenAI), reviews/r.md", f="major")])
    repo.commit("older\n\n" + D0)
    repo.write("reviews/a-newer.toml", [rec.format(s=sha, by="GPT Terra 6 (OpenAI), reviews/r.md", f="none")])
    repo.commit("newer\n\n" + D0)
    repo.g("mv", "reviews", "audits")
    (repo.d / "SIGNOFF.toml").write_bytes(b"\xef\xbb\xbf" + (TOML + '[review]\ndir = "audits"\n').encode())
    repo.commit("move\n\n" + D0)
    assert lines(repo, "f.py") == [("A2", "F0")]
