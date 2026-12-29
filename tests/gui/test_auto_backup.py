import os
import shutil
import time

import pytest


def wait_until(condition, timeout=10.):
    end = time.time() + timeout
    while not condition() and time.time() < end:
        time.sleep(0.05)
    return condition()


@pytest.mark.parametrize("gui", [{"gui_config": {
    "HISTORY_ENABLED": False, "AUTO_BACKUP_ENABLED": True, "AUTO_RECOVERY_LOCK_ENABLED": True,
    "AUTO_BACKUP_DYNAMIC_STORAGE_INTERVAL": 0.5}}], indirect=True, ids=["with auto backup"])
def test_recover_unsaved_changes_after_crash(gui, monkeypatch, tmp_path):
    """Changes are stored automatically and offered for recovery when RAFCON is started after a crash"""
    from gi.repository import Gtk
    from rafcon.core.state_machine import StateMachine
    from rafcon.core.states.execution_state import ExecutionState
    from rafcon.core.states.hierarchy_state import HierarchyState
    from rafcon.core.storage import storage
    from rafcon.gui.models import auto_backup
    from rafcon.gui.utils.dialog import RAFCONCheckBoxTableDialog
    from rafcon.utils.constants import RAFCON_TEMP_PATH_BASE
    manager = gui.core_singletons.state_machine_manager
    models = gui.singletons.state_machine_manager_model.state_machines
    # RAFCON writes this file on a normal start and removes it when it is closed
    lock_file = os.path.join(RAFCON_TEMP_PATH_BASE, "lock")
    open(lock_file, "a").close()

    saved_path = str(tmp_path / "saved")
    root_state = HierarchyState("root")
    root_state.add_state(ExecutionState("first"))
    storage.save_state_machine_to_path(StateMachine(root_state), saved_path)
    state_machine = storage.load_state_machine_from_path(saved_path)
    gui(manager.add_state_machine, state_machine)
    backup = models[state_machine.state_machine_id].auto_backup

    # an unsaved change is stored in the backup, but not in the state machine itself
    new_state = ExecutionState("second")
    gui(state_machine.root_state.add_state, new_state)
    gui(setattr, new_state, "script_text", "def execute(self, inputs, outputs, gvm):\n    return 7\n")
    backup_path = backup.meta["last_backup"]["file_system_path"]

    def is_stored(path):
        scripts = (tmp_path / path).glob("*/script.py")
        return any("return 7" in script.read_text() for script in scripts)
    assert wait_until(lambda: is_stored(backup_path) and backup.lock_file is not None)
    with models[state_machine.state_machine_id].storage_lock:  # wait until the backup is complete
        assert not is_stored(saved_path)

    # a crash leaves these files behind; pretend that they belong to another process
    crashed_folder = tmp_path / "rafcon" / "0"
    shutil.copytree(RAFCON_TEMP_PATH_BASE, crashed_folder)
    dirty_lock, = (crashed_folder / "runtime_backup").glob("dirty_lock_*")
    dirty_lock.write_text(dirty_lock.read_text().replace(RAFCON_TEMP_PATH_BASE, str(crashed_folder)))
    gui(manager.remove_state_machine, state_machine.state_machine_id)
    os.remove(lock_file)
    monkeypatch.setattr(auto_backup, "MY_RAFCON_TEMP_PATH", str(tmp_path / "rafcon"))

    # the next start finds them and shows a dialog
    found = gui(auto_backup.check_for_crashed_rafcon_instances)
    assert [entry[1] for entry in found if entry[0]] == ["0"]
    dialog, = gui(lambda: [w for w in Gtk.Window.list_toplevels() if isinstance(w, RAFCONCheckBoxTableDialog)])
    gui(dialog.response, 1)

    recovered = next(iter(manager.state_machines.values()))
    assert {state.name for state in recovered.root_state.states.values()} == {"first", "second"}
    recovered_state = next(state for state in recovered.root_state.states.values() if state.name == "second")
    assert "return 7" in recovered_state.script_text
    assert recovered.marked_dirty
    assert recovered.file_system_path == saved_path
    # it is not offered a second time
    assert not dirty_lock.exists()
    assert not [entry for entry in gui(auto_backup.check_for_crashed_rafcon_instances) if entry[0]]
