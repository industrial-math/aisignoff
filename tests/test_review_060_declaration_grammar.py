"""Two readings of a declaration that differed (0.60.0): the duplicate generation of one form was lost next to the other
form, and a description lost one carriage return more than the same bytes in a commit."""
import subprocess

import pytest

from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401

BOXES = ("- [x] **G2** AI-generated\n- [x] **G3** AI-autonomous\n\n- [x] **Claude Opus 5.5** (Anthropic)\n")
ONE_BOX = BOXES.replace("[x] **G2**", "[ ] **G2**")


def landed(tmp_path, body, extra=""):
    """lint of a repository whose last commit has BODY; with EXTRA, entries that name it as {sha}."""
    r = Repo(tmp_path)
    r.write("f.py", ["one"])
    sha = r.commit("add f\n\n" + body)
    if extra:
        r.write("SIGNOFF.toml", [HIST + extra.format(sha=sha)])
        r.commit("correct\n\n" + DECL)
    return r.cli("lint", "--landed")


@pytest.mark.parametrize("body", [DECL + "\n" + BOXES, BOXES + "\n" + DECL,
                                  "AI-Generation: G2\n" + DECL + "\n" + ONE_BOX], ids=["lines first", "boxes first",
                                                                                      "two lines"])
def test_a_duplicate_generation_is_an_error_next_to_the_other_form(tmp_path, body):
    code, out = landed(tmp_path, body)
    assert code == 1 and ("more than one generation level (G2, G3)" in out
                          or "conflicting AI-Generation trailers (G2, G3)" in out), out


def test_the_two_forms_alone_still_agree(tmp_path):
    code, out = landed(tmp_path, DECL + "\n" + ONE_BOX)
    assert code == 0, out


def test_a_generation_correction_settles_it(tmp_path):
    entry = '[[commits]]\ncommit = "{sha}"\nAI-Generation = "G3"\nAssisted-by = ["Claude Opus 5.5 (Anthropic)"]\n'
    code, out = landed(tmp_path, DECL + "\n" + BOXES, entry)
    assert code == 0, out


def test_a_correction_of_another_axis_does_not(tmp_path):
    entry = '[[commits]]\ncommit = "{sha}"\nHuman-Review = "H1"\nReviewed-by = ["Dev"]\n'
    code, out = landed(tmp_path, DECL + "\n" + BOXES, entry)
    assert code == 1 and "more than one generation level" in out, out


@pytest.mark.parametrize("end,valid", [("\n", True), ("\r\n", True), ("\r\r\n", False), ("\r \n", False)],
                         ids=["lf", "crlf", "cr crlf", "lone cr"])
def test_a_description_reads_like_the_commit_it_becomes(tmp_path, end, valid):
    body = DECL.replace("G3\n", "G3" + end).encode()
    desc = tmp_path / "description"
    desc.write_bytes(body)
    d = tmp_path / "project"
    d.mkdir()
    r = Repo(d)
    r.g("switch", "-qc", "topic")
    r.write("f.py", ["one"])
    r.commit("edit")
    args = ("--base", "main", "--declare-from", str(desc), "--author", "Dev")
    codes = {"check-pr": r.cli("check-pr", "--topic", "topic", "--landing-branch", "main", *args)[0],
             "lint": r.cli("lint", *args)[0]}
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--squash", "topic")
    subprocess.run(["git", "-C", str(d), "commit", "-q", "--cleanup=verbatim", "-F", "-"], input=b"land\n\n" + body,
                   check=True)
    codes["landed"] = r.cli("lint", "--landed")[0]
    assert codes == dict.fromkeys(codes, 0 if valid else 1)
