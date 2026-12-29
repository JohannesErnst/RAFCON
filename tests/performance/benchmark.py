"""Benchmarks for the execution, the memory consumption and the graphical editor

Run from the root of the repository, with a display for the GUI benchmarks::

    python -m tests.performance.benchmark                 # all benchmarks
    python -m tests.performance.benchmark execute zoom    # only some of them
    python -m tests.performance.benchmark --output result.json --compare tests/performance/benchmark_2.6.0.json

Every benchmark runs in its own process. Times are the median of several runs. Numbers from different computers cannot be
compared with each other, so record the numbers of the old version on the same computer first.
"""
import argparse
import gc
import json
import logging
import os
import platform
import statistics
import subprocess
import sys
import threading
import time

EMPTY_SCRIPT = "def execute(self, inputs, outputs, gvm):\n    return 0\n"
FORWARD_SCRIPT = """def execute(self, inputs, outputs, gvm):
    for name in list(inputs):
        if name.startswith("in"):
            outputs["out" + name[2:]] = inputs[name]
    return 0
"""
BENCHMARKS = {
    "create": [[500, 0], [100, 4]],
    "execute": [["core", 0], ["gui", 0], ["core", 4], ["core", 10]],
    "load": [["core", 2500], ["gui", 1000]],
    "open": [[101, 0], [101, 4]],
    "zoom": [[3, 50]],
}


# ---------------------------------------------------------------- state machines

def create_chain(name, number_of_states, number_of_values=0):
    """Create a hierarchy state with a sequence of states, which pass values on by scoped variables"""
    from rafcon.core.states.execution_state import ExecutionState
    from rafcon.core.states.hierarchy_state import HierarchyState
    root = HierarchyState(name)
    scoped_variables = [root.add_scoped_variable("v%d" % i, "float", 1.0) for i in range(number_of_values)]
    last_state = None
    for i in range(number_of_states):
        state = ExecutionState("state %d" % i)
        root.add_state(state)
        state.script_text = FORWARD_SCRIPT if number_of_values else EMPTY_SCRIPT
        if last_state is None:
            root.set_start_state(state.state_id)
        else:
            root.add_transition(last_state.state_id, 0, state.state_id, None)
        for j, scoped_variable in enumerate(scoped_variables):
            input_port = state.add_input_data_port("in%d" % j, "float")
            output_port = state.add_output_data_port("out%d" % j, "float")
            root.add_data_flow(root.state_id, scoped_variable, state.state_id, input_port)
            root.add_data_flow(state.state_id, output_port, root.state_id, scoped_variable)
        last_state = state
    root.add_transition(last_state.state_id, 0, root.state_id, 0)
    return root


def create_groups(number_of_states, group_size=50):
    from rafcon.core.states.hierarchy_state import HierarchyState
    root = HierarchyState("root")
    last_state = None
    for i in range(number_of_states // group_size):
        state = create_chain("group %d" % i, group_size)
        root.add_state(state)
        if last_state is None:
            root.set_start_state(state.state_id)
        else:
            root.add_transition(last_state.state_id, 0, state.state_id, None)
        last_state = state
    root.add_transition(last_state.state_id, 0, root.state_id, 0)
    return root


def create_nested(depth, number_of_children):
    """Create `depth` nested levels. Returns the root state and the ids of the nested states from outside to inside"""
    from rafcon.core.states.execution_state import ExecutionState
    from rafcon.core.states.hierarchy_state import HierarchyState
    root = parent = HierarchyState("root")
    path = []
    for level in range(depth):
        nested_state = HierarchyState("level %d" % (level + 1))
        parent.add_state(nested_state)
        path.append(nested_state.state_id)
        for i in range(number_of_children - 1):
            parent.add_state(ExecutionState("state %d" % i))
        parent = nested_state
    return root, path


# ---------------------------------------------------------------- helpers

def start_core():
    from tests import utils
    utils.initialize_environment_core(libraries={})
    logging.disable(logging.CRITICAL)
    return lambda function, *args: function(*args)


def start_gui():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GObject, GLib, Gdk, Gtk  # noqa: F401, must be loaded before the GUI thread starts
    from tests import utils
    utils.run_gui(gui_config={"HISTORY_ENABLED": True, "AUTO_BACKUP_ENABLED": False}, libraries={},
                  patch_threading=False, timeout=30)
    logging.disable(logging.CRITICAL)
    return utils.call_gui_callback


def wait_for_idle_gui():
    """Wait until GTK has handled everything, including drawing"""
    from gi.repository import GLib
    idle = threading.Event()
    GLib.idle_add(lambda: idle.set(), priority=GLib.PRIORITY_LOW)
    idle.wait()


def get_memory():
    import psutil
    gc.collect()
    return psutil.Process().memory_info().rss / 1024


def add_state_machine(call, root_state):
    import rafcon.core.singleton as singleton
    from rafcon.core.state_machine import StateMachine
    state_machine = StateMachine(root_state)
    call(singleton.state_machine_manager.add_state_machine, state_machine)
    return state_machine


# ---------------------------------------------------------------- benchmarks

def benchmark_create(number_of_states, number_of_values):
    """Time for creating a state machine with the Python API"""
    start_core()
    start = time.perf_counter()
    create_chain("root", number_of_states, number_of_values)
    return {"seconds": round(time.perf_counter() - start, 2)}


def benchmark_execute(mode, number_of_values):
    """Time per executed state"""
    call = start_core() if mode == "core" else start_gui()
    import rafcon.core.singleton as singleton
    engine = singleton.state_machine_execution_engine
    number_of_states = 500 if mode == "core" and not number_of_values else 50
    state_machine = add_state_machine(call, create_chain("root", number_of_states, number_of_values))
    if mode == "gui":
        wait_for_idle_gui()
    durations = []
    for _ in range(9):
        start = time.perf_counter()
        call(engine.start, state_machine.state_machine_id)
        state_machine.root_state.join()
        durations.append(time.perf_counter() - start)
        engine.join()
        if mode == "gui":
            wait_for_idle_gui()
        call(state_machine.clear_execution_histories)
    # the first run includes the preparation of all scripts
    return {"ms_per_state": round(statistics.median(durations[1:]) / number_of_states * 1e3, 3)}


def benchmark_save(number_of_states, path):
    """Not a benchmark on its own, creates the state machine for `benchmark_load`"""
    start_core()
    from rafcon.core.state_machine import StateMachine
    from rafcon.core.storage import storage
    storage.save_state_machine_to_path(StateMachine(create_groups(number_of_states)), path)


def benchmark_load(mode, number_of_states):
    """Time and memory for loading a state machine, in the GUI including its models and the editor"""
    import tempfile
    call = start_core() if mode == "core" else start_gui()
    import rafcon.core.singleton as singleton
    from rafcon.core.storage import storage
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "state_machine")
        # in another process, as Python would reuse the memory of this state machine for the loaded one
        run("save", [number_of_states, path])
        memory = get_memory()
        start = time.perf_counter()
        state_machine = call(storage.load_state_machine_from_path, path)
        call(singleton.state_machine_manager.add_state_machine, state_machine)
        if mode == "gui":
            wait_for_idle_gui()
        duration = time.perf_counter() - start
        number = state_machine.root_state.get_states_statistics(0)[0]
        return {"seconds": round(duration, 2), "kb_per_state": round((get_memory() - memory) / number, 1)}


def benchmark_open(number_of_states, number_of_values):
    """Time until the editor shows a state machine with two data flows per state and value"""
    call = start_gui()
    root_state = create_chain("root", number_of_states - 1, number_of_values)
    start = time.perf_counter()
    add_state_machine(call, root_state)
    wait_for_idle_gui()
    return {"seconds": round(time.perf_counter() - start, 2), "data_flows": len(root_state.data_flows)}


def benchmark_zoom(depth, number_of_children):
    """Time per zoom step and size of the cached images, with a state of each level filling the view"""
    call = start_gui()
    from gi.repository import GLib
    import rafcon.gui.singleton as gui_singleton
    root_state, path = create_nested(depth, number_of_children)
    state_machine = add_state_machine(call, root_state)
    wait_for_idle_gui()
    time.sleep(1)
    machine_id = state_machine.state_machine_id
    machine_model = gui_singleton.state_machine_manager_model.state_machines[machine_id]
    editor = gui_singleton.main_window_controller.get_controller("state_machines_editor_ctrl").get_controller(machine_id)
    view, canvas = editor.view.editor, editor.canvas

    def update():
        if hasattr(view, "_canvas"):  # gaphas 2 does not update by itself after the zoom has changed
            view.request_update((), canvas.get_all_items())
        while GLib.MainContext.default().pending():
            GLib.MainContext.default().iteration(False)

    def zoom(factor, x, y):
        matrix = view._matrix  # the public attribute does not exist in gaphas 2
        offset_x, offset_y = (matrix[4] - x) / matrix[0], (matrix[5] - y) / matrix[3]
        matrix.translate(-offset_x, -offset_y)
        matrix.scale(factor, factor)
        matrix.translate(offset_x, offset_y)

    def show(state_view):
        width_of_view, height_of_view = view.get_width(), view.get_height()
        to_view = view.get_matrix_i2v(state_view)
        width, height = to_view.transform_distance(state_view.width, state_view.height)
        zoom(0.8 * min(width_of_view / width, height_of_view / height),
             *to_view.transform_point(state_view.width / 2, state_view.height / 2))
        x, y = view.get_matrix_i2v(state_view).transform_point(state_view.width / 2, state_view.height / 2)
        view._matrix.translate((width_of_view / 2 - x) / view._matrix[0], (height_of_view / 2 - y) / view._matrix[3])
        update()

    def step(factor):
        width_of_view, height_of_view = view.get_width(), view.get_height()
        start = time.perf_counter()
        zoom(factor, width_of_view / 2, height_of_view / 2)
        update()
        return time.perf_counter() - start

    def get_size_of_images():
        images = [getattr(o, "_ImageCache__image", None) for o in gc.get_objects() if type(o).__name__ == "ImageCache"]
        return sum(image.get_stride() * image.get_height() for image in images if image) / 1e6

    result = {}
    state_model = machine_model.root_state
    for level in range(depth + 1):
        if level:
            state_model = state_model.states[path[level - 1]]
        call(show, canvas.get_view_for_model(state_model))
        durations = [call(step, factor) for factor in (1.1, 1 / 1.1) * 3]
        result["level %d ms_per_step" % level] = round(statistics.median(durations) * 1e3, 1)
        result["level %d image_mb" % level] = round(get_size_of_images())
    return result


# ---------------------------------------------------------------- command line

def run(name, arguments):
    process = subprocess.run([sys.executable, "-m", "tests.performance.benchmark", "--single", name,
                              json.dumps(arguments)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for line in process.stdout.splitlines():
        if line.startswith("RESULT "):
            return json.loads(line[len("RESULT "):])
    sys.stderr.write(process.stderr[-3000:])
    raise RuntimeError("Benchmark {} {} failed".format(name, arguments))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", metavar="benchmark", help=", ".join(BENCHMARKS))
    parser.add_argument("--output", help="write the results to this JSON file")
    parser.add_argument("--compare", help="show the results of this JSON file as well")
    parser.add_argument("--single", nargs=2, help=argparse.SUPPRESS)
    options = parser.parse_args()

    if options.single:
        name, arguments = options.single
        # the GUI cannot be left cleanly in the middle of a benchmark
        threading.excepthook = sys.excepthook = lambda *args: (
            sys.__excepthook__(*(args if len(args) == 3 else args[0][:3])), sys.stderr.flush(), os._exit(1))
        result = globals()["benchmark_" + name](*json.loads(arguments))
        print("RESULT " + json.dumps(result), flush=True)
        os._exit(0)

    if unknown := set(options.names) - set(BENCHMARKS):
        parser.error("unknown benchmark: " + ", ".join(sorted(unknown)))
    reference = {}
    if options.compare:
        with open(options.compare) as file:
            reference = json.load(file)["results"]
    results = {}
    for name in options.names or BENCHMARKS:
        for arguments in BENCHMARKS[name]:
            key = " ".join(map(str, [name] + arguments))
            results[key] = run(name, arguments)
            for quantity, value in results[key].items():
                old_value = reference.get(key, {}).get(quantity)
                print("{:<16} {:<22} {:>10}{}".format(
                    key, quantity, value, "" if old_value is None else "   (reference: {})".format(old_value)), flush=True)
    if options.output:
        with open(options.output, "w") as file:
            json.dump({"python": platform.python_version(), "results": results}, file, indent=1)
            file.write("\n")


if __name__ == "__main__":
    main()
