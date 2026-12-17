"""The findings of the independent review of 0.29.1: a review folder moved while SIGNOFF.toml had a table 0.29 refuses,
the description's AI review ordered before the reviews that have landed, a default branch whose SIGNOFF.toml 0.29
can't read in the check before the merge, and the units of a SHA-256 repository."""
import json
import subprocess

import pytest

from aisignoff.project import Project
from pr_check import check_pr, pr_report
from test_review_018 import Repo, no_ci  # noqa: F401

DECL = ("AI-Generation: G3\nAssisted-by: Claude Opus 5.5 (Anthropic)\nHuman-Review: H1\nReviewed-by: Jane Doe\n"
        "AI-Review: A0\n")
G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane Doe\nAI-Review: A0\n"


def record(blob, name, findings):
    return (f'[[attestations]]\npath = "f.py"\nblob = "{blob}"\nAI-Review = "A2"\n'
            f'AI-Reviewed-by = "GPT Sol 6.2 (OpenAI), reviews/{name}.md"\nAI-Review-Findings = "{findings}"\n')


def findings(repo, files=None):
    if files is None:
        code, out = repo.cli("report", "--json")
        assert code == 0, out
        files = json.loads(out)["files"]
    f = next(x for x in files if x["path"] == "f.py")
    return [p["Findings"] for p in f["parts"] for a, b in p["runs"] for _ in range(a, b + 1)]


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    return d


# ---------------------------------------------------------------- M1: a folder moved under a table 0.29 refuses
@pytest.mark.parametrize("old", ['[policy]\n"*" = { human = "H1" }\n', '[history]\nmerge-method = "rebase"\n'])
def test_a_folder_moved_under_an_old_setting_keeps_the_order_of_the_reviews(repo, old):
    toml = 'version = 4\n[history]\nenabled = true\n[review]\ndir = "reviews"\n'
    r = Repo(repo, toml.replace("[history]\n", old.replace("[history]\n", "") + "[history]\n")
             if "policy" in old else toml.replace("enabled = true\n", 'enabled = true\nmerge-method = "rebase"\n'))
    r.write("f.py", ["def f():", "    return 1"])
    r.commit("add f\n\n" + DECL)
    blob = r.g("rev-parse", "HEAD:f.py")
    for name, level in (("zz-first", "none"), ("aa-second", "critical")):  # the later one sorts first by name
        r.write(f"reviews/{name}.md", ["report"])
        r.write(f"reviews/{name}.toml", [record(blob, name, level)])
        r.commit(f"review {name}")
    r.g("mv", "reviews", "audits")
    text = (repo / "SIGNOFF.toml").read_text().replace('dir = "reviews"', 'dir = "audits"')
    (repo / "SIGNOFF.toml").write_text(text)
    r.commit("move the review folder")
    (repo / "SIGNOFF.toml").write_text('version = 4\n[history]\nenabled = true\n[review]\ndir = "audits"\n')
    r.commit("0.29: remove the old setting")
    assert findings(r) == ["F3", "F3"]


# ---------------------------------------------------------------- the description's review counts last
def test_the_changes_own_review_counts_after_the_reviews_that_have_landed(repo, tmp_path):
    # 0.37.0: the change's review is its "self" record, recorded by the commit that lands it
    r = Repo(repo, "version = 4\n[history]\nenabled = true\n")
    r.write("f.py", ["def f():", "    return 1"])
    r.commit("add f\n\n" + DECL)
    blob = r.g("rev-parse", "HEAD:f.py")
    r.write("reviews/r.md", ["ok"])
    r.write("reviews/r.toml", [record(blob, "r", "none")])
    r.commit("review: none")
    r.write("f.py", ["def f():", "    return 2"])
    r.commit("change f\n\n" + G0)
    r.g("switch", "-qc", "pr")
    r.write("f.py", ["def f():", "    return 1"])  # back to the content the landed review saw
    r.write("pr-review.md", ["critical"])
    r.write("reviews/pr.toml", ['[[attestations]]\ncommit = "self"\nAI-Review = "A2"\n'
                                'AI-Reviewed-by = "GPT Sol 6.2 (OpenAI), pr-review.md"\nAI-Review-Findings = "critical"'])
    r.commit("restore f")
    desc = tmp_path / "d.md"
    desc.write_text(DECL)
    assert findings(r, pr_report(r, desc)["files"])[1] == "F3"  # as after the merge


# ---------------------------------------------------------------- a default branch 0.29 can't read
def test_the_check_before_the_merge_stops_on_a_default_branch_it_cant_read(repo, tmp_path):
    r = Repo(repo, 'version = 4\n[policy]\n"*" = { human = "H0" }\n[history]\nenabled = true\n')
    r.write("f.py", ["x = 1"])
    r.commit("c1\n\n" + DECL)
    r.g("switch", "-qc", "pr")
    (repo / "SIGNOFF.toml").write_text("version = 4\n[history]\nenabled = true\n")
    r.write("f.py", ["x = 1", "y = 2"])
    r.commit("remove [policy]")
    desc = tmp_path / "d.md"
    desc.write_text(G0)
    code, out = check_pr(r, str(desc))
    assert code == 2 and ("of the default branch can't be read" in out or "was removed in aisignoff" in out)


# ---------------------------------------------------------------- the units of a SHA-256 repository
def test_the_units_of_a_sha256_repository_are_found_in_one_pass(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "r"
    d.mkdir()
    if subprocess.run(["git", "init", "-q", "--object-format=sha256", "-b", "main", str(d)]).returncode:
        pytest.skip("git without SHA-256 repositories")
    for k, v in (("user.name", "Dev"), ("user.email", "d@x"), ("commit.gpgsign", "false")):
        subprocess.run(["git", "-C", str(d), "config", k, v], check=True)
    (d / "SIGNOFF.toml").write_text("version = 4\n[history]\nenabled = true\n")
    (d / "image.bin").write_bytes(b"\0binary")
    (d / "empty").write_bytes(b"")
    subprocess.run(["git", "-C", str(d), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(d), "commit", "-qm", "add\n\n" + DECL], check=True)
    from aisignoff.history import History
    calls = []
    read_steps = History._file_steps

    def steps(self, span):
        calls.append(span)
        return read_steps(self, span)

    monkeypatch.setattr(History, "_file_steps", steps)
    project = Project(d)
    files = {f.path: f for f in project.results(quiet=True)}
    assert len(calls) == 1
    for path in ("image.bin", "empty"):
        assert files[path].parts[0].lines == 1
        assert project.history.origins[path] == {("landed", calls[0], path, None)}
