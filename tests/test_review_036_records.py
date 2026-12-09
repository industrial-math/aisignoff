"""The review of the draft 1.0 contract at 0.35.3 (reviews/2026-12-09-v0.35.3-contract-fable.md), the records part:
full commit hashes wherever one is stored (finding 5), key lines next to ticked boxes (3), history mode without a work
tree under lint --strict (4), file names under a file system encoding that isn't UTF-8 (16), a record file that isn't
UTF-8 deleted by a pull request (18), and a NUL in a string of SIGNOFF.toml (19)."""
import pytest

from aisignoff.config import ConfigError, load
from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401


@pytest.fixture
def repo(tmp_path):
    d = tmp_path / "repo"
    d.mkdir()
    return Repo(d)


# ---------------------------------------------------------------- 5. full hashes
@pytest.mark.parametrize("entry", [
    '[[commits]]\ncommit = "{c}"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n',
    '[[attestations]]\ncommit = "{c}"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n',
    '[history]\nenabled = true\nai-reviews-since = "{c}"\n',
    '[history]\nenabled = true\nrequire-trailers-since = "{c}"\n',
])
def test_an_abbreviated_hash_in_signoff_toml_names_the_full_one(repo, entry):
    sha = repo.g("rev-parse", "HEAD")
    text = HIST.replace('[history]\nenabled = true\ndefault-branch = "main"\n', "") + entry.format(c=sha[:9])
    if "[history]" not in entry:
        text += '[history]\nenabled = true\n'
    (repo.d / "SIGNOFF.toml").write_text(text)
    with pytest.raises(ConfigError, match=f'= "{sha[:9]}" is abbreviated: a full commit hash is required .*'
                                          f"git rev-parse {sha[:9]}.*here that is {sha}"):
        load(repo.d)
    code, out = repo.cli("lint")
    assert code == 2 and sha in out and "Traceback" not in out, out
    (repo.d / "SIGNOFF.toml").write_text(text.replace(sha[:9], sha))
    load(repo.d)


def test_an_abbreviated_hash_in_a_record_file_stops_every_command(repo, tmp_path):
    sha = repo.g("rev-parse", "HEAD")
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/r.toml", ["[[attestations]]", f'commit = "{sha[:7]}"', 'AI-Review = "A2"',
                                  'AI-Reviewed-by = "GPT Sol 6 (OpenAI), reviews/r.md"', 'AI-Review-Findings = "none"'])
    repo.commit("review")
    for args in (("lint",), ("report", "--json"), ("badge", "--out", str(tmp_path / "b"))):
        code, out = repo.cli(*args)
        assert code == 2 and f"reviews/r.toml [[attestations]] entry 1: 'commit' = \"{sha[:7]}\" is abbreviated" in out \
            and f"here that is {sha}" in out, out


def test_a_hash_that_no_commit_starts_with_names_none(repo):
    (repo.d / "SIGNOFF.toml").write_text(HIST + '\n[[commits]]\ncommit = "0000000"\nHuman-Review = "H2"\n'
                                                'Reviewed-by = "Jane"\n')
    code, out = repo.cli("lint")
    assert code == 2 and "is abbreviated" in out and "here that is" not in out, out


def test_the_commands_write_the_full_hash(repo):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\n" + DECL)
    code, out = repo.cli("correct", sha[:7], "-H", "H2", "--reviewed-by", "Jane")
    assert code == 0, out
    assert f'commit = "{sha}"' in (repo.d / "SIGNOFF.toml").read_text()
    assert repo.cli("lint")[0] == 0


# ---------------------------------------------------------------- 3. key lines next to ticked boxes
BOXES = ("- [x] **G3** AI-autonomous\n- [x] **Claude Opus 6** (Anthropic)\n- [x] **H1** I ran the tests\n"
         "- [ ] **A1** A new AI session\n- [x] **A3** A different model, deeper. Model and report: GPT Sol 6.2 (OpenAI), "
         "reviews/r.md\n\nAI-Review-Findings: none\n")
KEYS = ("\nAI-Generation: G2\nAssisted-by: Claude Opus 6 (Anthropic)\nHuman-Review: H2\nReviewed-by: Jane\n"
        "AI-Review: A1\nAI-Reviewed-by: Claude Opus 6 (Anthropic), new session\n")


def errors(repo, name="f.py"):
    from aisignoff.project import Project
    return [e for e in {r.path: r for r in Project(repo.d).results(quiet=True)}[name].errors]


def test_an_entry_settles_only_the_axes_it_gives(repo):
    repo.write("reviews/r.md", ["report"])
    repo.write("f.py", ["a"])
    sha = repo.commit("both forms\n\n" + BOXES + KEYS)
    found = errors(repo)
    assert {a for a in ("AI-Generation", "Human-Review", "AI-Review") if any(f"gives {a} differently" in e
                                                                              for e in found)} == \
        {"AI-Generation", "Human-Review", "AI-Review"}, found
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n')
    repo.commit("settle the human review\n\n" + DECL)
    found = errors(repo)
    assert not any("Human-Review differently" in e for e in found)
    assert any("AI-Generation differently" in e for e in found) and any("AI-Review differently" in e for e in found)
    assert repo.cli("lint")[0] == 1
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nAI-Generation = "G3"\nAssisted-by = "Claude Opus 6 (Anthropic)"\n')
    repo.commit("settle the generation\n\n" + DECL)
    found = errors(repo)
    # no entry gives an AI review, so none settles one the two forms give differently
    assert [e for e in found if "differently" in e] and all("AI-Review differently" in e for e in found
                                                            if "differently" in e)
    (repo.d / "SIGNOFF.toml").write_text((repo.d / "SIGNOFF.toml").read_text().replace(
        'default-branch = "main"\n', f'default-branch = "main"\nai-reviews-since = "{sha}"\n'))
    repo.commit("start the AI reviews fresh\n\n" + DECL)
    code, out = repo.cli("lint")
    assert code == 0, out


def test_axes_the_two_forms_give_alike_are_declared(repo, tmp_path):
    # G3 with the same model, and A0 (no A box ticked) as the key line says; only the human review differs (the
    # boxes' is by the author)
    alike = ("- [x] **G3** AI-autonomous\n- [x] **Claude Opus 6** (Anthropic)\n- [x] **H1** I ran the tests\n"
             "- [ ] **A1** A new AI session\n\nAI-Generation: G3\nAssisted-by: Claude Opus 6 (Anthropic)\n"
             "Human-Review: H1\nReviewed-by: Max\nAI-Review: A0\n")
    repo.write("f.py", ["a"])
    sha = repo.commit("alike\n\n" + alike)
    found = [e for e in errors(repo) if "differently" in e]
    assert len(found) == 1 and "Human-Review differently" in found[0], found
    code, out = repo.cli("badge", "--commits", "--out", str(tmp_path / "b"))
    assert code == 0, out
    import json
    assert "unknown" not in json.loads((tmp_path / "b" / "ai-generation.json").read_text())["message"]
    assert "unknown" in json.loads((tmp_path / "b" / "ai-human-review.json").read_text())["message"]
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H1"\nReviewed-by = "Max"\n')
    repo.commit("settle\n\n" + DECL)
    code, out = repo.cli("lint")
    assert code == 0, out


def test_a_description_with_both_forms_fails_only_where_they_differ(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("g.py", ["x"])
    repo.commit("g")
    alike = ("- [x] **G3** AI-autonomous\n- [x] **Claude Opus 5.5** (Anthropic)\n- [x] **H1** I ran the tests\n"
             "- [ ] **A1** A new AI session\n\nAI-Generation: G3\nAssisted-by: Claude Opus 5.5 (Anthropic)\n"
             "AI-Review: A0\n")
    desc = tmp_path / "d.md"
    desc.write_text(alike)
    code, out = repo.cli("lint", "--declare-from", str(desc), "--author", "Dev", "--base", "main")
    assert code == 0, out
    desc.write_text(alike.replace("AI-Review: A0", "AI-Review: A1"))
    code, out = repo.cli("lint", "--declare-from", str(desc), "--author", "Dev", "--base", "main")
    assert code == 1 and "gives AI-Review differently" in out and "AI-Generation differently" not in out, out


# ---------------------------------------------------------------- 4. history mode without a work tree
def test_lint_strict_fails_on_the_fallback_to_the_annotations(tmp_path, monkeypatch, capsys):
    from aisignoff.cli import main
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    d = tmp_path / "export"
    d.mkdir()
    (d / "SIGNOFF.toml").write_text('version = 4\n[history]\nenabled = true\n\n[[annotations]]\npath = "**"\n'
                                    'AI-Generation = "G0"\nHuman-Review = "H3"\nReviewed-by = "Jane"\n')
    (d / "code.txt").write_text("x\n")
    assert main(["--root", str(d), "lint"]) == 0
    out = capsys.readouterr()
    # one warning, with the others on stdout (not also on stderr)
    assert "! [history] is enabled, but this is a directory outside a git work tree" in out.out and not out.err
    assert main(["--root", str(d), "lint", "--strict"]) == 1
    assert "✗ [history] is enabled" in capsys.readouterr().out
    # the commands that don't show warnings still say it
    assert main(["--root", str(d), "report"]) == 0
    assert "warning: [history] is enabled" in capsys.readouterr().err


# ---------------------------------------------------------------- 18. a record file that isn't UTF-8
def test_a_pull_request_may_delete_a_record_file_that_isnt_utf8(repo, tmp_path):
    repo.write("a.txt", ["one"])
    sha = repo.commit("a\n\n" + DECL)
    (repo.d / "reviews").mkdir()
    (repo.d / "reviews/r.toml").write_bytes(b"# caf\xe9\n[[attestations]]\ncommit = \"" + sha.encode() +
                                            b"\"\nAI-Review = \"A1\"\nAI-Reviewed-by = \"M\"\nAI-Review-Findings = \"none\"\n")
    repo.commit("a record that landed past the check")
    code, out = repo.cli("lint")
    assert code == 2 and "reviews/r.toml: not UTF-8 text" in out, out
    repo.g("switch", "-qc", "del")
    repo.g("rm", "-q", "reviews/r.toml")
    repo.commit("delete it")
    desc = tmp_path / "d.md"
    desc.write_text("Deletes a record file that can't be read.\n")
    code, out = repo.cli("lint", "--declare-from", str(desc), "--base", "main", "--author", "Dev")
    assert code == 0 and "only deletes record files" in out, out


# ---------------------------------------------------------------- 19. a NUL in a string
@pytest.mark.parametrize("text", [
    '[history]\nenabled = true\ndefault-branch = "ma\\u0000in"\n',
    '[history]\nenabled = true\nignore-revs-file = "x\\u0000y"\n',
    '[history]\nenabled = true\n[[attestations]]\npath = "a\\u0000.txt"\nblob = "' + "a" * 40 + '"\n'
    'Human-Review = "H2"\nReviewed-by = "T"\n',
    '[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Ja\\u0000ne"\n',
    '"ex\\u0000clude" = []\n',
])
def test_a_nul_in_signoff_toml_is_a_configuration_error(repo, text):
    (repo.d / "SIGNOFF.toml").write_text("version = 4\n" + text)
    code, out = repo.cli("lint")
    assert code == 2 and "NUL character" in out and "Traceback" not in out, out


def test_a_nul_in_a_record_file_is_a_configuration_error(repo):
    sha = repo.g("rev-parse", "HEAD")
    repo.write("reviews/r.toml", ["[[attestations]]", f'commit = "{sha}"', 'AI-Review = "A1"',
                                  'AI-Reviewed-by = "M\\u0000"', 'AI-Review-Findings = "none"'])
    code, out = repo.cli("lint")
    assert code == 2 and "reviews/r.toml: 'attestations[1].AI-Reviewed-by' holds a NUL character" in out, out


# ---------------------------------------------------------------- 16. file names under another file system encoding
def _run(d, *args, env=None):
    import os
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "aisignoff", *args], cwd=d, capture_output=True,
                       env={**os.environ, **(env or {})})
    return r.returncode, r.stdout, r.stderr


@pytest.mark.parametrize("args", [("lint",), ("report", "--json"), ("report", "--tree", "--json"),
                                  ("diff", "HEAD~1", "--json")])
def test_a_non_ascii_name_gives_the_same_result_under_any_locale(tmp_path, args):
    d = tmp_path / "repo"
    d.mkdir()
    repo = Repo(d, HIST.replace("[history]\n", '[history]\nundeclared = "error"\n'))
    repo.write("café.txt", ["undeclared"])
    repo.write("reviews/ü.md", ["a report"])
    repo.commit("add café.txt, declaring nothing")
    default = _run(d, *args)
    ascii_fs = _run(d, *args, env={"PYTHONUTF8": "0", "LC_ALL": "C", "LANG": "C"})
    assert default[0] == ascii_fs[0] and default[1] == ascii_fs[1], (default, ascii_fs)
    if args[0] != "diff":  # diff's totals name no file
        assert b"caf\xc3\xa9.txt" in default[1]  # UTF-8 output, whatever the locale
    if args == ("lint",):
        assert default[0] == 1


def test_a_listed_file_that_cant_be_looked_at_is_an_error(repo, tmp_path):
    import os
    repo.write("locked/f.txt", ["x"])
    repo.write("gone.txt", ["y"])
    repo.commit("files\n\n" + DECL)
    (repo.d / "gone.txt").unlink()  # deleted in the work tree, not staged: left out, as before
    assert repo.cli("lint")[0] == 0
    os.chmod(repo.d / "locked", 0)
    try:
        if os.access(repo.d / "locked", os.R_OK | os.X_OK):
            pytest.skip("running as a user that permissions don't stop")
        code, out = repo.cli("lint")
    finally:
        os.chmod(repo.d / "locked", 0o755)
    assert code == 2 and "locked/f.txt can't be read" in out, out
