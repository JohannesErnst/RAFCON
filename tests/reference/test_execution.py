import pytest

from tests import utils as testing_utils
from tests.reference import reference


@pytest.mark.parametrize("path", reference.EXECUTED_STATE_MACHINES)
def test_execution_matches_reference(path):
    """The execution history has the same order of states, data and outcomes as in the reference version"""
    expected_items = reference.load(reference.EXECUTION_REFERENCE)[path]
    testing_utils.initialize_environment_core()
    try:
        items = reference.execute(path)
    finally:
        testing_utils.shutdown_environment_only_core()
    for index, (item, expected_item) in enumerate(zip(items, expected_items)):
        assert reference.shorten(item) == expected_item, "Item {} differs: {}".format(index, item)
    assert len(items) == len(expected_items)


if __name__ == '__main__':
    pytest.main(['-s', __file__])
