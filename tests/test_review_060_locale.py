"""check-pr gives one verdict in every locale (0.60.0): names from git stay as git gives them, and only a name that goes
to the file system takes its encoding. A C locale without Python's UTF-8 mode can't encode "é"."""
import json
import os
import subprocess
import sys

import pytest

from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401
from test_split_checks import GATE, STRICT

ASCII = {"LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0"}
UTF8 = {"LC_ALL": "C.UTF-8", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0"}


def run(cwd, locale, *args):
    r = subprocess.run([sys.executable, "-m", "aisignoff", *args], cwd=cwd, capture_output=True,
                       env={**os.environ, **locale})
    return r.returncode, r.stdout.decode(), r.stderr.decode()


def project(tmp_path, *, top="repo", below="", reviewed="new"):
    """A topic that edits code.txt, with its review in reviews/café.toml; the gate needs A1."""
    d = tmp_path / top
    d.mkdir()
    r = Repo(d)
    root = f"{below}/" if below else ""
    r.write(root + "SIGNOFF.toml", [HIST])
    r.write(root + GATE, [STRICT])
    r.write(root + "code.txt", ["old"])
    r.write(root + "naïve.txt", ["old"])
    r.commit("base\n\n" + DECL)
    r.g("switch", "-qc", "topic")
    r.write(root + "code.txt", ["new"])
    r.write(root + "naïve.txt", ["new"])
    r.commit("edit")
    r.write(root + "reviews/café.toml", [line for name in ("code.txt", "naïve.txt") for line in (
        "[[attestations]]", 'commit = "self"', f'path = "{name}"',
        f'blob = "{r.g("rev-parse", "HEAD:" + root + name) if reviewed == "new" else r.g("rev-parse", "main:" + root + name)}"',
        'AI-Review = "A1"', 'AI-Reviewed-by = "Reviewer"', 'AI-Review-Findings = "none"')])
    r.commit("review")
    (tmp_path / "description").write_text(DECL)
    r.root = d / below
    r.args = ("check-pr", "--base", r.g("rev-parse", "main"), "--topic", r.g("rev-parse", "topic"), "--landing-branch",
              "main", "--declare-from", str(tmp_path / "description"), "--author", "Dev")
    return r


@pytest.mark.parametrize("where", [{}, {"below": "prüfung/kern"}, {"top": "dépôt"}, {"top": "dépôt", "below": "prüfung"}],
                         ids=["root", "nested", "folder", "both"])
@pytest.mark.parametrize("reviewed,expected", [("new", 0), ("old", 1)])
def test_both_locales_give_one_result(tmp_path, where, reviewed, expected):
    r = project(tmp_path, reviewed=reviewed, **where)
    results = []
    for locale in (UTF8, ASCII):
        code, out, err = run(r.root, locale, *r.args)
        assert code == expected, (out + err)[-3000:]
        results.append(json.loads(out))
    assert results[0] == results[1]
    assert results[0]["comparison"]["project_root"] == (where.get("below") or ".")


@pytest.mark.parametrize("report,expected", [("reviews/prüfbericht.md", 0), ("reviews/fehlt é.md", 1)])
def test_a_report_is_found_by_its_name(tmp_path, report, expected):
    r = project(tmp_path, top="dépôt", below="prüfung")
    r.write("prüfung/reviews/prüfbericht.md", ["report"])
    record = r.root / "reviews/café.toml"
    record.write_text(record.read_text().replace('"A1"', '"A2"').replace(
        'AI-Reviewed-by = "Reviewer"', f'AI-Reviewed-by = "GPT Sol 6 (OpenAI)"\nAI-Review-Report = "{report}"'))
    tip = r.commit("report")
    args = [tip if a == r.args[4] else a for a in r.args]
    results = [run(r.root, locale, *args) for locale in (UTF8, ASCII)]
    assert [code for code, _, _ in results] == [expected, expected], results
    assert results[0][1] == results[1][1]


def test_a_protected_path_is_the_same_in_both(tmp_path):
    r = project(tmp_path, below="prüfung")
    r.write("prüfung/SIGNOFF.toml", [HIST, "# comment"])
    r.write("ci/é.yml", ["trusted"])
    tip = r.commit("protected")
    args = [tip if a == r.args[4] else a for a in r.args] + ["--protect-path", "ci/é.yml"]
    results = []
    for locale in (UTF8, ASCII):
        code, out, err = run(r.root, locale, *args)
        assert code == 0, (out + err)[-3000:]
        results.append(json.loads(out)["protection"])
    assert results[0] == results[1]
    assert results[0]["status"] == 1 and results[0]["changes"] == ["ci/é.yml", "prüfung/SIGNOFF.toml"]


def test_a_landing_branch_is_named_alike(tmp_path):
    r = project(tmp_path)
    r.g("branch", "-m", "main", "größe")
    r.g("switch", "-q", "größe")
    r.write("SIGNOFF.toml", [HIST.replace('"main"', '"größe"')])
    base = r.commit("rename\n\n" + DECL)
    r.g("switch", "-q", "topic")
    r.g("rebase", "-q", "größe")
    args = [{r.args[2]: base, r.args[4]: r.g("rev-parse", "HEAD"), "main": "größe"}.get(a, a) for a in r.args]
    results = [run(r.root, locale, *args) for locale in (UTF8, ASCII)]
    assert [code for code, _, _ in results] == [0, 0], results
    assert results[0][1] == results[1][1]


def test_legacy_lint_agrees(tmp_path):
    r = project(tmp_path, below="prüfung")
    args = ("lint", "--base", "main", "--declare-from", str(tmp_path / "description"), "--author", "Dev")
    assert [run(r.root, locale, *args)[0] for locale in (UTF8, ASCII)] == [0, 0]


def test_uncommitted_records_are_told_by_their_git_name(tmp_path):
    """The second loop: what the work tree changes of the committed records."""
    r = project(tmp_path)
    (r.root / "reviews/café.toml").write_text("changed")
    r.write("reviews/neu ü.toml", ["untracked"])
    script = ("import sys; from pathlib import Path; from aisignoff.config import committed_config, "
              "committed_review_records as f; r = Path('.'); a, b = f(r, committed_config(r)); "
              "print(ascii([sorted({x.filename for x in a}), b]))")
    seen = [subprocess.run([sys.executable, "-c", script], cwd=r.root, capture_output=True, text=True, check=False,
                           env={**os.environ, **locale}) for locale in (UTF8, ASCII)]
    assert [s.stdout.strip() for s in seen] == [ascii([["reviews/café.toml"], ["reviews/café.toml", "reviews/neu ü.toml"]])] * 2
