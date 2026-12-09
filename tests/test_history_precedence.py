"""How the declarations around a line combine: generation from the most specific, reviews from
the highest; the message formats that declare (scenarios of the second declaration review)."""
import json

import pytest

from aisignoff.history import parse_checkboxes, parse_trailers
from aisignoff.project import Project, ProjectError

from test_aisignoff import write
from test_history import G3, commit, edit_lines, git, repo, result, shares  # noqa: F401
from test_history_edges import TEMPLATE


def by_line(r):
    return {n: p for p in r.parts for a, b in p.runs for n in range(a, b + 1)}


def merge(repo, branch, message):
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", branch, "-m", message)


def D(g, h, a, by="Jane", ai=None):
    ai = ai or ("M, fresh session" if a == "A1" else "N, fresh session")  # A2 and A3: a different model
    # a message declares generation and human review only (0.37.0): A is kept in the calls for what they meant, and
    # written nowhere (an AI review is recorded in a record file); the message's AI review is A0
    s = f"AI-Generation: {g}\nHuman-Review: {h}\nReviewed-by: {by}"
    return s + ("\nAssisted-by: M" if g != "G0" else "")


# ------------------------------------------------------------------ message formats
def test_trailers_anywhere_in_the_body():
    tr = D("G3", "H1", "A1")
    for body in (f"Body.\n\n{tr}\n\nCo-Authored-By: C <c@x>",  # a co-author paragraph after them
                 f"Body.\n\n{tr}\n\n---------\n\nCo-authored-by: Bob <b@x>",  # GitHub's squash
                 f"{tr}\nThanks to Bob for the idea."):  # a prose line
        pieces = parse_trailers(body, "c")
        assert {i: p.level for i, p in pieces.items()} == {0: "G3", 1: "H1"}, body
    assert parse_trailers("```\nAI-Generation: G3\n```\n<!--\nHuman-Review: H2\n-->\n", "c") == {}


def test_ai_boxes_declare_nothing():
    # 0.37.0: a message declares generation and human review only; its A boxes, ticked or not, aren't read
    old = TEMPLATE.replace("- [ ] **A0** No AI review\n", "").replace("- [x] **A1**", "- [ ] **A1**")
    assert sorted(parse_checkboxes(old.format(a2=" ", model=""), "J", "c")) == [0, 1]
    ticked = TEMPLATE.replace("- [ ] **A0**", "- [x] **A0**")
    assert sorted(parse_checkboxes(ticked.format(a2="x", model="N"), "J", "c")) == [0, 1]


def test_boxes_in_code_blocks_and_other_bold_items_dont_count():
    text = "Docs\n\n```\n- [x] **G3** AI\n- [x] **H2** read\n```\n\n- [x] **Breaking change**\n"
    assert parse_checkboxes(text, "J", "c") == {}
    text = TEMPLATE.format(a2=" ", model="") + "\n## Checklist\n- [x] **Breaking change**\n"
    assert parse_checkboxes(text, "J", "c")[0].names == ("Claude Opus (Anthropic)", "Some Model 2")


def test_trailers_and_boxes_both_count_until_a_correction_settles_it(repo):
    edit_lines(repo, [1])
    boxes = TEMPLATE.format(a2=" ", model="")
    sha = commit(repo, "Docs\n\n" + boxes, "Human-Review: H2\nReviewed-by: Max")
    r, _ = result(repo)
    line = by_line(r)[1]
    assert line.declaration.short() == "G3 H2 A0"  # boxes give G3 and A1, the trailer H2
    # an error of the human review only, which the two forms give differently (0.36)
    assert [e for e in line.errors if "differently" in e] and all("Human-Review differently" in e
                                                                   for e in line.errors if "differently" in e)
    with open(repo / "SIGNOFF.toml", "a") as f:
        f.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H2"\nReviewed-by = "Max"\n')
    r, _ = result(repo)
    assert not any("differently" in e for e in r.errors)


# ------------------------------------------------------------------ precedence
def test_the_merge_commit_owns_its_lines_and_declares_them(repo):
    """0.27.0: the commits inside a merge declare nothing, not even a generation: the merge does."""
    git(repo, "checkout", "-q", "-b", "feature")
    edit_lines(repo, [2, 3])
    commit(repo, "agent", D("G3", "H0", "A1"))
    edit_lines(repo, [4], text="hand")
    hand = commit(repo, "by hand", "AI-Generation: G0\nHuman-Review: H3\nReviewed-by: Bob")
    edit_lines(repo, [5])
    commit(repo, "todo", "AI-Generation: TODO\nHuman-Review: TODO\nAI-Review: A1\nAI-Reviewed-by: M")
    merge(repo, "feature", "Merge feature\n\n" + D("G2", "H2", "A2"))
    r, project = result(repo)
    lines = by_line(r)
    # a commit inside can't say another generation for its lines, higher or lower
    assert lines[2].declaration.short() == "G2 H2 A0" and lines[2].kinds == ("commit", "commit", "commit")
    assert lines[4].declaration.short() == "G2 H2 A0" and lines[4].kinds[0] == "commit"
    # the review that a commit inside claims doesn't count, higher or lower: the pull request's does
    assert lines[4].declaration.reviewed_by == ("Jane",)
    assert lines[5].declaration.short() == "G2 H2 A0" and lines[5].kinds[0] == "commit"  # a TODO says nothing
    assert r.errors == [] and project.history_warnings == []
    with open(repo / "SIGNOFF.toml", "a") as f:  # a [[commits]] entry can say it: SIGNOFF.toml is reviewed
        f.write(f'\n[[commits]]\ncommit = "{hand}"\nAI-Generation = "G0"\n')
    r, project = result(repo)
    lines = by_line(r)
    # nor can a [[commits]] entry for it: it counts for nothing, with a warning
    assert lines[4].declaration.short() == "G2 H2 A0" and lines[4].kinds[0] == "commit"
    assert r.errors == [] and any("which declares nothing" in p for p in project.history_problems)  # 0.30: an error
    merge_sha = git(repo, "rev-parse", "HEAD")
    with open(repo / "SIGNOFF.toml", "a") as f:  # a correction of the merge reaches all its lines
        f.write(f'\n[[commits]]\ncommit = "{merge_sha}"\nHuman-Review = "H3"\nReviewed-by = "Rita"\n')
    lines = by_line(result(repo)[0])
    assert {lines[n].declaration.short() for n in (2, 3)} == {"G2 H3 A0"} and lines[5].declaration.short() == "G2 H3 A0"
    assert lines[4].declaration.short() == "G2 H3 A0"  # the entry for the commit inside still counts for nothing


def test_a_partial_declaration_doesnt_take_the_rest_from_the_file(repo):
    edit_lines(repo, [2])
    commit(repo, "AI change", "AI-Generation: G3\nAssisted-by: M")
    r, _ = result(repo)
    line = by_line(r)[2]
    # its AI review is A0, as every declaring message's (0.37.0)
    assert line.declaration.short() == "G3 -- A0" and line.kinds == ("commit", "required", "commit")
    assert any("declares levels, but no Human-Review" in e for e in line.errors)
    assert shares(r)["G0 H2 A0"] == 9  # lines of commits that declare nothing keep the file's levels


def test_a_pull_request_merged_into_another_declares_nothing(repo):
    """Stacked pull requests: B is merged into A, A into main. Only A's merge lands lines on main."""
    git(repo, "checkout", "-q", "-b", "a")
    edit_lines(repo, [2])
    commit(repo, "AI part of A")
    git(repo, "checkout", "-q", "-b", "b")
    edit_lines(repo, [3], text="hand")
    commit(repo, "by hand")
    edit_lines(repo, [4], text="hand")
    commit(repo, "by hand, and saying so", "AI-Generation: G0")
    git(repo, "checkout", "-q", "a")
    git(repo, "merge", "-q", "--no-ff", "b", "-m", "Merge B into A\n\n" + D("G0", "H3", "A0", by="Bob"))
    merge(repo, "a", "Merge A\n\n" + D("G3", "H2", "A2"))
    r, project = result(repo)
    lines = by_line(r)
    assert lines[2].declaration.short() == "G3 H2 A0"
    assert lines[3].declaration.short() == "G3 H2 A0"  # B's description doesn't count
    assert lines[4].declaration.short() == "G3 H2 A0"  # nor does a commit's G0 lower A's G3
    assert r.errors == [] and project.history_warnings == []


def test_stacked_pull_requests_land_the_same_whatever_the_method_and_order(repo):
    """The lines a commit lands on the default branch are the diff its pull request showed."""
    def stack():
        git(repo, "checkout", "-q", "-b", "a", "main")
        edit_lines(repo, [2])
        commit(repo, "A's agent", "AI-Generation: G3\nAssisted-by: M\nAI-Review: A1\nAI-Reviewed-by: M")
        git(repo, "checkout", "-q", "-b", "b")
        edit_lines(repo, [3], text="hand")
        commit(repo, "B, by hand", D("G0", "H3", "A0", by="Bob"))

    stack()  # B is merged into A, then A is squashed into main: one commit, A's description
    git(repo, "checkout", "-q", "a")
    git(repo, "merge", "-q", "--no-ff", "b", "-m", "Merge B into A\n\n" + D("G0", "H3", "A0", by="Bob"))
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--squash", "a")
    commit(repo, "A (#1)", D("G3", "H1", "A1"))
    lines = by_line(result(repo)[0])
    assert lines[2].declaration.short() == lines[3].declaration.short() == "G3 H1 A0"

    git(repo, "reset", "-q", "--hard", "HEAD~1")
    git(repo, "branch", "-q", "-D", "a", "b")
    stack()  # B lands first (it contains A's commit), then A, whose merge brings nothing new
    merge(repo, "b", "Merge B\n\n" + D("G3", "H2", "A2"))
    merge(repo, "a", "Merge A\n\n" + D("G3", "H1", "A1"))
    r, project = result(repo)
    lines = by_line(r)
    assert lines[2].declaration.short() == "G3 H2 A0"  # landed by B's merge, as B's diff into main showed it
    assert lines[3].declaration.short() == "G3 H2 A0"
    assert r.errors == []


def test_a_git_pull_merge_on_main_owns_what_it_brought_in(repo, capsys):
    from aisignoff.cli import main
    origin = repo.parent / "origin"
    git(repo.parent, "clone", "-q", str(repo), str(origin))
    git(origin, "config", "user.email", "o@x")
    git(origin, "config", "user.name", "O")
    git(origin, "checkout", "-q", "-b", "pr")
    edit_lines(origin, [2])
    commit(origin, "AI part")
    git(origin, "checkout", "-q", "main")
    git(origin, "merge", "-q", "--no-ff", "pr", "-m", "Merge PR 7\n\n" + D("G3", "H2", "A2"))
    edit_lines(repo, [9], text="direct")
    commit(repo, "direct", D("G0", "H3", "A0"))
    git(repo, "pull", "-q", "--no-rebase", "--no-edit", str(origin), "main")
    r, project = result(repo)
    lines = by_line(r)
    # the pull's merge commit landed the pull request's line on this main, and declares nothing
    assert lines[2].declaration.short() == "G0 H2 A0" and lines[9].declaration.short() == "G0 H3 A0"
    # 0.29: what the merge brought in isn't read, not even for a note
    capsys.readouterr()
    assert main(["--root", str(repo), "lint"]) == 0 and main(["--root", str(repo), "lint", "--strict"]) == 0  # a note (0.28.0)
    with open(repo / "SIGNOFF.toml", "a") as f:
        f.write(f'\n[[commits]]\ncommit = "{git(repo, "rev-parse", "HEAD")}"\nAI-Generation = "G3"\n'
                'Assisted-by = "M"\nHuman-Review = "H2"\nReviewed-by = "Jane"\n')
    r, project = result(repo)
    assert by_line(r)[2].declaration.short() == "G3 H2 A0" and project.history_warnings == []


def test_attestation_from_a_pull_request_survives_a_change_on_main(repo):
    git(repo, "checkout", "-q", "-b", "fix")
    edit_lines(repo, [1], text="fixed")
    commit(repo, "fix", D("G3", "H1", "A1"))
    blob = git(repo, "hash-object", "solver.py")
    with open(repo / "SIGNOFF.toml", "a") as f:
        f.write(f'\n[[attestations]]\npath = "solver.py"\nblob = "{blob}"\nHuman-Review = "H3"\nReviewed-by = "P"\n')
    commit(repo, "attest", D("G3", "H1", "A1"))
    git(repo, "checkout", "-q", "main")
    edit_lines(repo, [10], text="main")
    commit(repo, "main moves on", D("G0", "H2", "A0"))
    git(repo, "merge", "-q", "--no-ff", "fix", "-m", "Merge fix\n\n" + D("G3", "H1", "A1"))
    r, project = result(repo)
    assert project.history_problems == []
    lines = by_line(r)
    assert all(lines[n].declaration.short().startswith("G") and lines[n].declaration.get("Human-Review") == "H3"
               for n in range(1, 10))
    assert lines[10].declaration.short() == "G0 H2 A0"  # main's change since: not what was checked


# ------------------------------------------------------------------ the merge preview
def preview(repo, method, declare=True):
    """The merge preview that a pull request's CI run checks out: a merge of the pull request
    into the default branch that isn't on it."""
    # merge and squash land alike (0.29: no merge-method): METHOD only names the case
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "-b", "pr")
    edit_lines(repo, [2])
    commit(repo, "agent", "AI-Generation: G3\nAssisted-by: M\nHuman-Review: TODO\nAI-Review: A1\nAI-Reviewed-by: M")
    edit_lines(repo, [3], text="hand")
    commit(repo, "by hand", "AI-Generation: G0")
    git(repo, "checkout", "-q", "--detach", "main")
    git(repo, "merge", "-q", "--no-ff", "pr", "-m", "Merge the pull request into main")
    project = Project(repo)
    from aisignoff.model import Declaration
    declared = Declaration.from_mapping({"AI-Generation": "G3", "Assisted-by": ["M"], "Human-Review": "H2",
                                         "Reviewed-by": ["Jane"], "AI-Review": "A2",
                                         "AI-Reviewed-by": ["M, fresh"]}, "x") if declare else None
    r = next(r for r in project.results(declared=declared, base=base) if r.path == "solver.py")
    return [by_line(r)[n].declaration.short() for n in (2, 3)], r


def test_preview_of_a_merge(repo):
    assert preview(repo, "merge")[0] == ["G3 H2 A0", "G3 H2 A0"]  # a commit's G0 doesn't lower the description's G3


def test_preview_of_a_squash_ignores_the_branch_commits(repo):
    assert preview(repo, "squash")[0] == ["G3 H2 A0", "G3 H2 A0"]


def test_preview_without_the_description_fails_nothing(repo, capsys):
    from aisignoff.cli import main
    levels, r = preview(repo, "merge", declare=False)
    assert levels == ["G3 -- --", "G0 -- --"]  # the generation the commits say, shown; the reviews are the pull request's
    assert r.errors == [] and all(p.advisory for n, p in by_line(r).items() if n in (2, 3))
    capsys.readouterr()
    assert main(["--root", str(repo), "lint", "--strict"]) == 0
    assert "2 line(s) that aren't on the default branch yet" in capsys.readouterr().out


# ------------------------------------------------------------------ settings and warnings
def test_commits_entries_that_dont_apply_are_reported(repo):
    git(repo, "checkout", "-q", "-b", "gone")
    edit_lines(repo, [1])
    gone = commit(repo, "rebased away")
    git(repo, "checkout", "-q", "main")
    with open(repo / "SIGNOFF.toml", "a") as f:
        f.write(f'\n[[commits]]\ncommit = "{gone}"\nHuman-Review = "H3"\nReviewed-by = "R"\n')
    project = Project(repo)
    project.results(quiet=True)
    assert any("is not in the history of HEAD" in p for p in project.history_problems)


def test_ignore_whitespace_setting(repo):
    edit_lines(repo, [3])
    commit(repo, "hand", D("G0", "H3", "A0"))
    text = (repo / "solver.py").read_text().replace("new 3", "    new 3")
    (repo / "solver.py").write_text(text)
    commit(repo, "AI reindents", D("G3", "H1", "A1"))
    assert by_line(result(repo)[0])[3].declaration.short() == "G0 H3 A0"  # -w: a reindent keeps the line's
    toml = (repo / "SIGNOFF.toml").read_text().replace("enabled = true", "enabled = true\nignore-whitespace = false")
    (repo / "SIGNOFF.toml").write_text(toml)
    assert by_line(result(repo)[0])[3].declaration.short() == "G3 H1 A0"


# ------------------------------------------------------------------ 0.10 review
def test_a_hand_written_commit_inside_a_checked_pull_request(repo):
    """An AI review is of the change, whoever wrote a line: it stays on the lines a human wrote
    (before version 4, A1 was the self-check and didn't reach them)."""
    git(repo, "checkout", "-q", "-b", "feature")
    edit_lines(repo, [2], text="hand")
    hand = commit(repo, "by hand", "AI-Generation: G0\nHuman-Review: H2\nReviewed-by: Jane")
    edit_lines(repo, [3])
    commit(repo, "agent")
    merge(repo, "feature", "Merge feature\n\n" + D("G3", "H1", "A1"))
    assert by_line(result(repo)[0])[2].declaration.short() == "G3 H1 A0"  # the merge declares it
    with open(repo / "SIGNOFF.toml", "a") as f:
        f.write(f'\n[[commits]]\ncommit = "{hand}"\nAI-Generation = "G0"\n')
    lines = by_line(result(repo)[0])
    # 0.27.0: an entry for a commit inside a merge counts for nothing; the merge is what to correct
    assert lines[2].declaration.short() == "G3 H1 A0" and lines[2].errors == []
    assert lines[3].declaration.short() == "G3 H1 A0" and lines[3].errors == []


def test_a_review_claimed_inside_a_pull_request_doesnt_count(repo, capsys):
    from aisignoff.cli import main
    git(repo, "checkout", "-q", "-b", "contrib")
    edit_lines(repo, [2])
    sha = commit(repo, "contribution", D("G3", "H3", "A1", by="Jane Doe"))
    merge(repo, "contrib", "Merge contrib\n\n" + D("G3", "H0", "A1", by="Maintainer"))
    r, project = result(repo)
    assert by_line(r)[2].declaration.short() == "G3 H0 A0" and project.history_warnings == []
    capsys.readouterr()
    assert main(["--root", str(repo), "lint", "--strict"]) == 0
    with open(repo / "SIGNOFF.toml", "a") as f:  # a correction of the commit inside: only generation would count
        f.write(f'\n[[commits]]\ncommit = "{sha}"\nHuman-Review = "H3"\nReviewed-by = "Jane Doe"\n')
    r, project = result(repo)
    assert by_line(r)[2].declaration.short() == "G3 H0 A0"
    assert sum("inside a pull request" in p for p in project.history_problems) == 1  # 0.30: an error
    git(repo, "reset", "-q", "--hard", "HEAD~1")  # a pull request that leaves an axis to its commits: missing
    merge(repo, "contrib", "Merge contrib\n\nAI-Generation: G3\nAssisted-by: M\nAI-Review: A1\nAI-Reviewed-by: M")
    assert any("declares levels, but no Human-Review" in e for e in by_line(result(repo)[0])[2].errors)


def test_the_pull_requests_todo_wins(repo):
    git(repo, "checkout", "-q", "-b", "feature")
    edit_lines(repo, [2])
    commit(repo, "agent", D("G3", "H0", "A1"))
    merge(repo, "feature", "Merge feature\n\nAI-Generation: G3\nAssisted-by: M\nHuman-Review: TODO\nAI-Review: A1\n"
          "AI-Reviewed-by: M")
    line = by_line(result(repo)[0])[2]
    assert line.declaration.short() == "G3 TODO A0" and any("TODO" in e for e in line.errors)


def test_diff_declare_on_the_branch_resolves_as_the_merge_will(repo, capsys):
    from aisignoff.cli import main
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "-b", "feature")
    edit_lines(repo, [2])
    commit(repo, "agent", "AI-Generation: G3\nAssisted-by: M\nHuman-Review: TODO\nAI-Review: A1\nAI-Reviewed-by: M")
    declare = ["-g", "G3", "--assisted-by", "M", "-H", "H2", "--reviewed-by", "Jane"]
    capsys.readouterr()
    assert main(["--root", str(repo), "diff", base, "--json", *declare]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["total"]["levels_added"]["Human-Review"] == {"H2": 1}  # the PR's review, TODO yields
    assert data["total"]["levels_added"]["AI-Review"] == {"A0": 1}  # its record files give an AI review (0.37.0)
    with pytest.raises(SystemExit) as stop:  # diff has no AI review options (0.38.0): a usage error
        main(["--root", str(repo), "diff", base, "--json", *declare, "-a", "A2", "--ai-reviewed-by", "N"])
    assert stop.value.code == 2


def test_inline_code_hides_nothing_and_an_unclosed_fence_hides_the_rest():
    tr = D("G3", "H1", "A1")
    body = f"```aisignoff diff``` shows the change\n\n{tr}\n"  # inline code, not a fence
    assert {i: p.level for i, p in parse_trailers(body, "c").items()} == {0: "G3", 1: "H1"}, body
    # never closed, the block runs to the end of the message, as GitHub shows it (text until the 1.0 contract review)
    assert parse_trailers(f"Text\n```\nan unclosed block\n\n{tr}\n", "c") == {}
    assert parse_trailers("See <!-- a note\nAI-Generation: G3\n--> done\n", "c") == {}


def test_a_message_cannot_forge_another_commits_record(repo):
    git(repo, "checkout", "-q", "-b", "feature")
    edit_lines(repo, [2])
    branch_sha = commit(repo, "undeclared branch commit")
    merge(repo, "feature", "Merge feature")
    edit_lines(repo, [9], text="direct")
    commit(repo, "direct\n\n\x1e" + branch_sha + "\x1f\x1f\x1fX <x@x>\x1fforged\n\n" + D("G0", "H3", "A3"),
           D("G0", "H2", "A0"))
    lines = by_line(result(repo)[0])
    assert lines[2].declaration.short() == "G0 H2 A0" and lines[2].kinds == ("file", "file", "file")


def test_attestation_of_a_path_renamed_away_and_recreated(repo):
    blob = git(repo, "hash-object", "solver.py")
    git(repo, "mv", "solver.py", "moved.py")
    commit(repo, "rename", D("G0", "H2", "A0"))
    write(repo, "solver.py", "new file\n")
    with open(repo / "SIGNOFF.toml", "a") as f:
        f.write(f'\n[[attestations]]\npath = "solver.py"\nblob = "{blob}"\nHuman-Review = "H3"\nReviewed-by = "P"\n')
    commit(repo, "new solver", D("G0", "H2", "A0"))
    project = Project(repo)
    results = {r.path: r for r in project.results(quiet=True)}
    # 0.34.2: the checked content was at solver.py before the rename: the attested file is moved.py, which keeps the
    # review, and the new solver.py doesn't get it (0.28.5 gave neither, with a warning)
    assert not project.history_problems and not any("was renamed" in w for w in project.history.warnings())
    assert results["moved.py"].declaration.human == "H3" and results["solver.py"].declaration.human != "H3"


def test_what_is_landed_follows_the_default_branch_not_the_subject_or_the_environment(repo, monkeypatch):
    first = git(repo, "rev-parse", "HEAD")
    text = (repo / "SIGNOFF.toml").read_text().replace("enabled = true", f'enabled = true\nrequire-trailers-since = "{first}"')
    (repo / "SIGNOFF.toml").write_text(text)
    commit(repo, "config", D("G0", "H2", "A0"))
    git(repo, "checkout", "-q", "-b", "pr")
    edit_lines(repo, [3])
    commit(repo, "undeclared")
    git(repo, "checkout", "-q", "--detach", "main")
    git(repo, "merge", "-q", "--no-ff", "pr", "-m", "any subject")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    assert by_line(result(repo)[0])[3].errors == []  # not on main: the pull request isn't merged yet
    git(repo, "checkout", "-q", "-B", "main")  # the same commit, now main's
    assert any("require-trailers-since" in e for e in by_line(result(repo)[0])[3].errors)
    toml = (repo / "SIGNOFF.toml").read_text().replace("enabled = true", 'enabled = true\ndefault-branch = "trunk"')
    (repo / "SIGNOFF.toml").write_text(toml)
    project = Project(repo)
    with pytest.raises(ProjectError, match="default-branch: there is no branch trunk"):  # a configuration error
        project.results(quiet=True)


# ------------------------------------------------------------------ 0.10.1 review
def test_an_attestation_fills_the_landing_todo(repo, capsys):
    from aisignoff.cli import main
    edit_lines(repo, [2])
    commit(repo, "agent", "AI-Generation: G3\nAssisted-by: M\nHuman-Review: TODO\nAI-Review: A1\nAI-Reviewed-by: M")
    assert "TODO" in by_line(result(repo)[0])[2].declaration.short()
    assert main(["--root", str(repo), "attest", str(repo / "solver.py"), "-H", "H2", "--reviewed-by", "Jane"]) == 0
    line = by_line(result(repo)[0])[2]
    assert line.declaration.short() == "G3 H2 A0" and line.errors == []


def test_comments_in_code_spans_hide_nothing_and_unclosed_comments_hide_the_rest():
    tr = D("G3", "H1", "A1")
    body = f"Skip `<!--` comments in PR bodies.\n\n{tr}\n"
    assert {i: p.level for i, p in parse_trailers(body, "c").items()} == {0: "G3", 1: "H1"}, body
    # never closed, the comment runs to the end of the message, as GitHub shows it (text until the 1.0 contract review)
    assert parse_trailers(f"Text\n<!-- never closed\n\n{tr}\n", "c") == {}


def test_a_stray_fence_keeps_earlier_blocks_closed():
    body = "Example:\n```\nHuman-Review: H3\nReviewed-by: Jane Doe\n```\n\n" + D("G3", "H1", "A1") + "\n```\n"
    pieces = parse_trailers(body, "c")
    assert pieces[1].level == "H1" and pieces[1].names == ("Jane",) and not pieces[1].problems


def test_diff_declare_after_merging_the_base_into_the_branch(repo, capsys):
    from aisignoff.cli import main
    git(repo, "checkout", "-q", "-b", "feat")
    edit_lines(repo, [2])
    commit(repo, "agent part")
    git(repo, "checkout", "-q", "main")
    write(repo, "b.py", "main moved on\n")
    commit(repo, "direct on main", D("G0", "H3", "A0"))
    git(repo, "checkout", "-q", "feat")
    git(repo, "merge", "-q", "--no-ff", "-m", "Merge branch 'main' into feat", "main")
    capsys.readouterr()
    assert main(["--root", str(repo), "diff", "main", "--json", "-g", "G3", "--assisted-by", "M", "-H", "H1",
                 "--reviewed-by", "J"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["total"]["levels_added"]["AI-Generation"] == {"G3": 1}
    r = next(r for r in Project(repo).results(quiet=True) if r.path == "b.py")
    assert r.parts[0].declaration.short() == "G0 H3 A0"  # main's line stays main's


def test_a_hand_written_commit_can_have_any_ai_review(repo):
    edit_lines(repo, [2])
    commit(repo, "by hand", "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: J\nAI-Review: A1\nAI-Reviewed-by: M")
    line = by_line(result(repo)[0])[2]
    assert line.declaration.short() == "G0 H1 A0" and line.errors == []


def test_an_attestation_never_lowers_a_review_of_the_file_level(repo):
    """Lines whose commit declares nothing take the file level (G0 H2 A0 here): an attestation
    raises a review of theirs, and a lower one changes nothing."""
    edit_lines(repo, [2])
    commit(repo, "undeclared")
    blob = git(repo, "hash-object", "solver.py")
    with open(repo / "SIGNOFF.toml", "a") as f:
        f.write(f'\n[[attestations]]\npath = "solver.py"\nblob = "{blob}"\nHuman-Review = "H1"\nReviewed-by = "Low"\n')
    (repo / "reviews").mkdir(exist_ok=True)  # 0.30: an AI review goes only into a record file
    (repo / "reviews" / "r.md").write_text("report\n")
    (repo / "reviews" / "r.toml").write_text(f'[[attestations]]\npath = "solver.py"\nblob = "{blob}"\nAI-Review = "A2"\n'
                                             'AI-Reviewed-by = "N, reviews/r.md"\nAI-Review-Findings = "none"\n')
    line = by_line(result(repo)[0])[2]
    assert line.declaration.short() == "G0 H2 A2" and line.kinds == ("file", "file", "attestation")
    assert line.declaration.reviewed_by == ("Jane",) and line.errors == []


