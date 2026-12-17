import pytest


@pytest.fixture(autouse=True)
def not_the_run_of_this_repository(monkeypatch):
    """The tests' repositories aren't the run they are in: in a merge queue's run of this
    repository, GITHUB_REF would make every HEAD count as landed. In any run on GitHub, GITHUB_ACTIONS
    makes check-pr ask for --author."""
    for name in ("GITHUB_REF", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
