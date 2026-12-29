import pytest

from tests import utils as testing_utils
from tests.reference import reference


def test_saved_files_match_reference(monkeypatch):
    """Loading and saving a state machine gives the same files as in the reference version"""
    def no_console(*args):
        raise EOFError()
    monkeypatch.setattr("builtins.input", no_console)

    expected_files = reference.load(reference.SAVED_FILES_REFERENCE)
    differences = []
    testing_utils.initialize_environment_core()
    try:
        for path, expected in expected_files.items():
            saved = reference.save_and_hash_files(path)
            if isinstance(expected, str) or isinstance(saved, str):
                if saved != expected:
                    differences.append("{}: {}".format(path, saved if isinstance(saved, str) else "loadable"))
                continue
            for file_name in sorted(set(expected) | set(saved)):
                if file_name not in saved:
                    differences.append("{}: {} is missing".format(path, file_name))
                elif file_name not in expected:
                    differences.append("{}: {} is new".format(path, file_name))
                elif saved[file_name] != expected[file_name]:
                    differences.append("{}: {} has changed".format(path, file_name))
    finally:
        testing_utils.shutdown_environment_only_core()
    assert not differences, "\n".join(differences)


if __name__ == '__main__':
    pytest.main(['-s', __file__])
