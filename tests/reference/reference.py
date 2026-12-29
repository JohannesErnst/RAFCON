"""Compare the behaviour of RAFCON with a recorded reference version

The reference in `tests/reference/data` was recorded with RAFCON 2.6.0. It is meant to stay unchanged during a refactoring.
If the behaviour changes on purpose, record it again and explain the difference in the commit:

    python -m tests.reference.reference
"""

import hashlib
import json
import os
import re

from tests import utils as testing_utils

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SAVED_FILES_REFERENCE = os.path.join(DATA_PATH, "saved_files.json")
EXECUTION_REFERENCE = os.path.join(DATA_PATH, "execution.json")

REPOSITORY_PATH = os.path.dirname(testing_utils.TESTS_PATH)
STATE_MACHINE_ROOTS = [
    os.path.join("tests", "assets", "unit_test_state_machines"),
    os.path.join("source", "rafcon", "share", "rafcon", "examples"),
    os.path.join("source", "rafcon", "share", "rafcon", "libraries"),
]

# entries of statemachine.json that depend on the time or the RAFCON version
VOLATILE_KEYS = ("creation_time", "last_update", "used_rafcon_version")

# State machines that finish by themselves with the same history in every run, without GUI, ROS or random numbers
EXECUTED_STATE_MACHINES = [
    os.path.join(STATE_MACHINE_ROOTS[0], name) for name in (
        "99_bottles_of_beer_no_wait",
        "autoscroll_test",
        "bake_sm",
        "error_propagation_test",
        "hierarchy_library",
        "library_runtime_value_test",
        "preemption_behaviour_test_sm",
        "return_none_test_sm",
        "run_to_selected_state_test",
        "stepping_test",
        "stepping_test_with_library",
        "test_custom_entry_point",
        "test_run_this_state",
        "validity_check_test",
    )
] + [
    os.path.join(STATE_MACHINE_ROOTS[1], name) for name in (
        os.path.join("functionality_examples", "decider_statemachine"),
        os.path.join("tutorials", "barrier_concurrency_state"),
        os.path.join("tutorials", "print_info_and_wait"),
    )
]


def find_state_machines():
    """Get the paths of all state machines and libraries in the repository, relative to its root"""
    paths = []
    for root in STATE_MACHINE_ROOTS:
        for path, folders, files in os.walk(os.path.join(REPOSITORY_PATH, root)):
            if "statemachine.json" in files:
                paths.append(os.path.relpath(path, REPOSITORY_PATH))
                del folders[:]
    return sorted(paths)


def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _normalize_file(path):
    """Get the content of a file without differences that have no meaning, such as the order of the keys"""
    with open(path, encoding="utf-8") as f:
        content = f.read()
    if not path.endswith(".json"):
        return content
    data = json.loads(content)
    if os.path.basename(path) == "statemachine.json":
        data = {key: value for key, value in data.items() if key not in VOLATILE_KEYS}
    return json.dumps(data, sort_keys=True)


def save_and_hash_files(state_machine_path):
    """Load a state machine, save it to another folder and hash the files

    :return: a dictionary from the relative path of each file to its hash, or a text if the state machine cannot be loaded
    """
    from rafcon.core.storage import storage
    try:
        state_machine = storage.load_state_machine_from_path(os.path.join(REPOSITORY_PATH, state_machine_path))
    except Exception:  # e.g. RAFCON asks on the console for the path of a missing library
        return "not loadable"
    target_path = testing_utils.get_unique_temp_path()
    storage.save_state_machine_to_path(state_machine, target_path)
    hashes = {}
    for path, _, files in os.walk(target_path):
        for file_name in files:
            file_path = os.path.join(path, file_name)
            hashes[os.path.relpath(file_path, target_path)] = _hash(_normalize_file(file_path))
    return hashes


def _describe_value(value):
    if isinstance(value, Exception):  # the text differs between Python versions
        return type(value).__name__
    # the default representation of an object contains its address
    return re.sub(r" at 0x[0-9a-f]+", "", repr(value))


def _describe_data(data):
    return ", ".join("{}: {}".format(key, _describe_value(data[key])) for key in sorted(data, key=str))


def _describe_history(execution_history):
    items = []
    for item in execution_history:
        description = [type(item).__name__, item.path]
        if hasattr(item, "call_type_str"):
            description.append(item.call_type_str)
            description.append(_describe_data(item.child_state_input_output_data))
            description.append(_describe_data({"{} {}".format(key, scoped_data.name): scoped_data.value
                                               for key, scoped_data in item.scoped_data.items()}))
        if getattr(item, "outcome", None) is not None:
            description.append("outcome {}".format(item.outcome.outcome_id))
        items.append(" | ".join(description))
        # the order of concurrent states depends on the order of their folders on the file system
        for branch in sorted(_describe_history(history) for history in getattr(item, "execution_histories", [])):
            items.extend("  " + child_item for child_item in branch)
    return items


def execute(state_machine_path, timeout=20):
    """Run a state machine and describe its execution history

    :return: one string for each history item, with the state, the inputs or outputs, the scoped data and the outcome
    """
    from rafcon.core.singleton import global_variable_manager, state_machine_execution_engine, state_machine_manager
    from rafcon.core.storage import storage
    for name in global_variable_manager.get_all_keys():
        global_variable_manager.delete_variable(name)
    state_machine = storage.load_state_machine_from_path(os.path.join(REPOSITORY_PATH, state_machine_path))
    state_machine_id = state_machine_manager.add_state_machine(state_machine)
    try:
        state_machine_execution_engine.start(state_machine_id)
        if not state_machine_execution_engine.join(timeout):
            state_machine_execution_engine.stop()
            state_machine_execution_engine.join()
            raise RuntimeError("{} did not finish within {} seconds".format(state_machine_path, timeout))
        return _describe_history(state_machine.execution_histories[-1])
    finally:
        state_machine_manager.remove_state_machine(state_machine_id)


def shorten(history_item):
    """Keep the readable part of an item and replace its data by a hash"""
    parts = history_item.split(" | ")
    return "{} {}".format(" ".join(parts[:2]), _hash(history_item))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _store(data, path):
    os.makedirs(DATA_PATH, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write("\n")


def record():
    testing_utils.initialize_environment_core()
    _store({path: save_and_hash_files(path) for path in find_state_machines()}, SAVED_FILES_REFERENCE)
    _store({path: [shorten(item) for item in execute(path)] for path in EXECUTED_STATE_MACHINES}, EXECUTION_REFERENCE)
    testing_utils.shutdown_environment_only_core()


if __name__ == "__main__":
    record()
