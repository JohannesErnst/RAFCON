import subprocess
import sys

SCRIPT = """
import sys


class NoGui:
    def find_spec(self, name, path=None, target=None):
        if name == "gi" or name.startswith(("gi.", "rafcon.gui")):
            raise ImportError("The core must not import " + name)


sys.meta_path.insert(0, NoGui())
import rafcon.core.start
import rafcon.core.singleton
from rafcon.core.state_machine import StateMachine
from rafcon.core.states.barrier_concurrency_state import BarrierConcurrencyState
from rafcon.core.states.execution_state import ExecutionState
from rafcon.core.states.hierarchy_state import HierarchyState

root = HierarchyState("root")
state_id = root.add_state(ExecutionState("state", state_id="STATE"))
root.states[state_id].description = "text"
root.change_state_type(root.states[state_id], BarrierConcurrencyState)
assert type(root.states[state_id]) is BarrierConcurrencyState
root.change_state_type(root.states[state_id], ExecutionState)
assert type(root.states[state_id]) is ExecutionState and root.states[state_id].description == "text"
state_machine = StateMachine(root)
state_machine.change_root_state_type(BarrierConcurrencyState)
assert type(state_machine.root_state) is BarrierConcurrencyState
"""


def test_core_does_not_need_the_gui():
    subprocess.run([sys.executable, "-c", SCRIPT], check=True, timeout=60)
