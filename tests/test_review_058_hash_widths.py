"""0.58.0: a stored hash is a full object name of its repository. 40 hex digits are a full SHA-1 name and an
abbreviation in a SHA-256 repository: a configuration error (exit code 2) there, wherever the hash is stored."""
import json
import subprocess

import pytest

from aisignoff.config import Config, parse_record_file
from aisignoff.history import commit_of_hash
from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401


@pytest.fixture(params=["sha1", "sha256"])
def repo(request, tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_DEFAULT_HASH", request.param)
    d = tmp_path / "project"
    d.mkdir()
    r = Repo(d)
    if r.g("rev-parse", "--show-object-format") != request.param:
        pytest.skip("git without SHA-256 repositories")
    r.write("f", ["a"])
    r.commit("base\n\n" + DECL)
    return r


def wrong(name):
    """The name with the other format's length: cut, or with digits added."""
    return name[:40] if len(name) == 64 else name + "0" * 24


def text_of(r, name):
    return "is abbreviated" if len(name) == 64 else "has 64 hex digits, but a full hash of this repository has 40"


def record(r, **entry):
    values = {"AI-Review": "A1", "AI-Reviewed-by": "Nova, new session", "AI-Review-Findings": "none", **entry}
    r.write("reviews/r.toml", ["[[attestations]]", *[f'{k} = "{v}"' for k, v in values.items()]])


@pytest.mark.parametrize("where", ["require-trailers-since", "ai-reviews-since", "commits", "attestation commit",
                                   "attestation blob", "record commit", "record blob", "record self blob", "ignore"])
def test_the_other_length_is_a_configuration_error(repo, where):
    r = repo
    sha, blob = r.g("rev-parse", "HEAD"), r.g("rev-parse", "HEAD:f")
    names = {"commit": sha, "blob": blob}
    if where.endswith("since"):
        (r.d / "SIGNOFF.toml").write_text(HIST.replace("[history]", f'[history]\n{where} = "{wrong(sha)}"'))
    elif where == "commits":
        (r.d / "SIGNOFF.toml").write_text(HIST + f'[[commits]]\ncommit = "{wrong(sha)}"\nHuman-Review = "H2"\n'
                                                 'Reviewed-by = "Pat"\n')
    elif where.startswith("attestation"):
        key = where.split()[-1]
        (r.d / "SIGNOFF.toml").write_text(HIST + f'[[attestations]]\npath = "f"\n{key} = "{wrong(names[key])}"\n'
                                                 'Human-Review = "H2"\nReviewed-by = "Pat"\n')
    elif where == "record commit":
        record(r, commit=wrong(sha))
    elif where == "record blob":
        record(r, path="f", blob=wrong(blob))
    elif where == "record self blob":
        record(r, commit="self", path="f", blob=wrong(blob))
    else:
        r.write(".git-blame-ignore-revs", [wrong(sha)])
    r.commit("store it\n\n" + DECL)
    for command in (("lint", "--landed"), ("report", "--json"), ("gc",)):
        code, out = r.cli(*command)
        assert code == 2 and text_of(r, sha) in out and "Traceback" not in out, (command, out)
    if where in ("commits", "ai-reviews-since", "require-trailers-since", "attestation commit"):
        code, out = r.cli("badge", "--commits", "--out", str(r.d.parent / "badges"))
        assert code == 2 and text_of(r, sha) in out, out


@pytest.mark.parametrize("where", ["record", "ignore"])
def test_the_checks_before_the_merge_give_a_verdict(repo, tmp_path, where):
    r = repo
    r.g("switch", "-qc", "topic")
    sha = r.g("rev-parse", "main")
    r.write("f", ["b"])
    if where == "ignore":
        r.write(".git-blame-ignore-revs", [wrong(sha)])
    else:
        r.g("add", "f")
        record(r, commit="self", path="f", blob=wrong(r.g("rev-parse", ":f")))
    r.commit("edit")
    body = tmp_path / "body"
    body.write_text(DECL)
    args = ("--base", "main", "--declare-from", str(body), "--author", "Dev")
    code, out = r.cli("check-pr", "--topic", "topic", *args)
    result = json.loads(out)
    assert code == result["candidate"]["status"] == 2 and text_of(r, sha) in result["candidate"]["output"]
    assert result["protection"]["status"] == (1 if where == "ignore" else 0)
    code, out = r.cli("lint", *args)
    assert code == 2 and text_of(r, sha) in out


def test_a_change_can_repair_the_stored_hash(repo, tmp_path):
    """The old entry covers no line, so the change that corrects it isn't held to it."""
    r = repo
    sha = r.g("rev-parse", "HEAD")
    entry = '[[attestations]]\npath = "f"\ncommit = "{}"\nHuman-Review = "H2"\nReviewed-by = "Pat"\n'
    (r.d / "SIGNOFF.toml").write_text(HIST + entry.format(wrong(sha)))
    record(r, commit=wrong(sha))
    r.commit("broken\n\n" + DECL)
    r.g("switch", "-qc", "topic")
    (r.d / "SIGNOFF.toml").write_text(HIST + entry.format(sha))
    r.g("rm", "-q", "reviews/r.toml")
    r.commit("repair")
    body = tmp_path / "body"
    body.write_text(DECL)
    code, out = r.cli("check-pr", "--base", "main", "--topic", "topic", "--declare-from", str(body), "--author", "Dev")
    assert code == 0, out


def test_options_take_what_git_resolves(repo):
    r = repo
    sha = r.g("rev-parse", "HEAD")
    for rev in (sha[:40], sha[:12], sha.upper()):
        code, out = r.cli("attest", "--commit", rev, "f", "-H", "H2", "--reviewed-by", "Pat")
        assert code == 0, out
        assert f'commit = "{sha}"' in (r.d / "SIGNOFF.toml").read_text()
        r.g("checkout", "-q", "SIGNOFF.toml")
    code, out = r.cli("attest", "--at", sha[:40], "f", "-H", "H2", "--reviewed-by", "Pat")
    assert code == 0, out


def test_a_hash_is_never_another_name(repo):
    r = repo
    sha = r.g("rev-parse", "HEAD")
    r.g("tag", "-a", "v1", "-m", "v1")
    assert commit_of_hash(r.d, sha) == commit_of_hash(r.d, sha.upper()) == sha
    for other in (wrong(sha), r.g("rev-parse", "v1"), r.g("rev-parse", "HEAD:f"), sha[:-1] + ("0" if sha[-1] != "0" else "1")):
        assert commit_of_hash(r.d, other) is None
    if len(sha) == 40:
        r.g("update-ref", "refs/heads/" + wrong(sha), sha)
        assert commit_of_hash(r.d, wrong(sha)) is None


def test_without_a_repository_both_lengths_are_read(tmp_path):
    from aisignoff.history import check_hash_widths
    for width in (40, 64):
        text = (f'[[attestations]]\ncommit = "{"a" * width}"\nAI-Review = "A1"\nAI-Reviewed-by = "Nova"\n')
        config = Config(path=None)
        config.review_attestations = parse_record_file(text, "reviews/r.toml")
        if subprocess.run(["git", "-C", str(tmp_path), "rev-parse"], capture_output=True).returncode:
            check_hash_widths(tmp_path, config)
