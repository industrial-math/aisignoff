import pytest


@pytest.fixture(autouse=True)
def not_the_run_of_this_repository(monkeypatch):
    """The tests' repositories aren't the run they are in: in a merge queue's run of this
    repository, GITHUB_REF would make every HEAD count as landed. In any run on GitHub, GITHUB_ACTIONS
    makes check-pr ask for --author."""
    for name in ("GITHUB_REF", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)


def pytest_addoption(parser):
    parser.addoption("--part", metavar="K/N", help="run only the K-th of N parts of the tests (scripts/run_tests.py)")


def pytest_collection_modifyitems(config, items):
    """--part K/N: every N-th test of the sorted ids, so that the N parts are disjoint and make up the whole suite
    even if two processes collect in a different order. Neighbours (the slow conformance cases) go to different
    parts, which keeps the parts about equally long without a list of timings. The tests keep their order."""
    part = config.getoption("--part")
    if part is None:
        return
    try:
        k, n = map(int, part.split("/"))
    except ValueError:
        k, n = 0, 0
    if not 1 <= k <= n:
        raise pytest.UsageError(f"--part {part}: expected K/N with 1 <= K <= N")
    chosen = set(sorted(item.nodeid for item in items)[k - 1::n])
    config.hook.pytest_deselected(items=[item for item in items if item.nodeid not in chosen])
    items[:] = [item for item in items if item.nodeid in chosen]
