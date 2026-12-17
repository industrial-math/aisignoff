"""The parts of scripts/run_tests.py (--part, conftest.py): a test that no part runs would be missed silently."""
from types import SimpleNamespace

import pytest

from conftest import pytest_collection_modifyitems


def part(ids, value):
    dropped = []
    config = SimpleNamespace(getoption=lambda name: value, hook=SimpleNamespace(
        pytest_deselected=lambda items: dropped.extend(items)))
    items = [SimpleNamespace(nodeid=i) for i in ids]
    pytest_collection_modifyitems(config, items)
    assert len(items) + len(dropped) == len(ids)
    return [item.nodeid for item in items]


@pytest.mark.parametrize("n", [1, 2, 3, 4, 12])
def test_the_parts_are_disjoint_and_make_up_the_suite(n):
    ids = [f"t.py::test[{i}]" for i in range(11)]
    # each process may collect in another order
    parts = [part(ids[k:] + ids[:k], f"{k}/{n}") for k in range(1, n + 1)]
    assert sorted(i for p in parts for i in p) == sorted(ids)


def test_without_a_part_every_test_runs_in_its_order():
    assert part(["b", "a"], None) == ["b", "a"]


@pytest.mark.parametrize("value", ["0/4", "5/4", "1", "a/b"])
def test_a_part_that_doesnt_exist_is_an_error(value):
    with pytest.raises(pytest.UsageError):
        part(["a"], value)
