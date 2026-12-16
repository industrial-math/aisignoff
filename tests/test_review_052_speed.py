"""Shared first-parent evidence should need only a few blame calls."""

from aisignoff import history
from aisignoff.project import Project
from test_review_018 import Repo, no_ci  # noqa: F401
from test_reviews_0331 import D0


def test_repeated_content_reviews_share_snapshot_blame(tmp_path, monkeypatch):
    repo = Repo(tmp_path)
    repo.write("f", ["original", "survives"])
    original = repo.commit("add f\n\n" + D0)
    blob = repo.g("rev-parse", f"{original}:f")
    repo.write("f", ["edited", "survives"])
    repo.commit("edit one line\n\n" + D0)
    content_review = (f'[[attestations]]\npath = "f"\nblob = "{blob}"\n'
                      'AI-Review = "A1"\nAI-Reviewed-by = "Reviewer"\nAI-Review-Findings = "none"\n')
    commit_review = (f'[[attestations]]\ncommit = "{original}"\n'
                     'AI-Review = "A1"\nAI-Reviewed-by = "Reviewer"\nAI-Review-Findings = "major"\n')
    repo.write("reviews/r.toml", [content_review] * 16 + [commit_review])
    repo.commit("record landed reviews")

    blame_calls = []
    git = history._git

    def count(root, *args, **kwargs):
        if args[0] == "blame":
            blame_calls.append(args)
        return git(root, *args, **kwargs)

    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    monkeypatch.setattr(history, "_git", count)
    result = next(r for r in Project(repo.d).results(quiet=True) if r.path == "f")
    assert [(p.declaration.ai, p.declaration.findings, p.runs) for p in result.parts] == [
        ("A0", None, [[1, 1]]),
        ("A1", "major", [[2, 2]]),
    ]
    assert len(blame_calls) <= 3  # the base and the historical snapshot
