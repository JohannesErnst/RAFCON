"""Every mouse tool of the graphical editor, used with real mouse events"""
from contextlib import contextmanager

import pytest

# noinspection PyUnresolvedReferences
from tests.gui.conftest import gui  # noqa: F401
from tests import input_utils
from tests.user_input.editor import Editor, wait_until

pytestmark = [
    pytest.mark.user_input,
    pytest.mark.skipif(not input_utils.is_available(), reason="needs an X server with the XTEST extension"),
]


@contextmanager
def pressed(key):
    input_utils.press_key(key)
    try:
        yield
    finally:
        input_utils.release_key(key)


@pytest.fixture
def editor(gui):  # noqa: F811
    """A root state with the states a, b and c and the hierarchy state h, which contains the state child"""
    from rafcon.core.states.execution_state import ExecutionState
    from rafcon.core.states.hierarchy_state import HierarchyState
    root = HierarchyState("root")
    states = {name: ExecutionState(name) for name in ("a", "b", "c")}
    states["h"] = HierarchyState("h")
    for state in states.values():
        root.add_state(state)
    states["child"] = ExecutionState("child")
    states["h"].add_state(states["child"])
    states["a"].add_output_data_port("out", "int")
    states["b"].add_input_data_port("in", "int")
    editor = Editor(gui, root)
    editor.root = root
    for name, state in states.items():
        setattr(editor, name, state)

    def set_layout():
        layout = {"a": (0.08, 0.15), "b": (0.6, 0.15), "c": (0.08, 0.6), "h": (0.6, 0.6)}
        width, height = editor.model.root_state.get_meta_data_editor()["size"]
        for name, (x, y) in layout.items():
            model = editor.get_model(states[name])
            model.set_meta_data_editor("rel_pos", (x * width, y * height))
            model.set_meta_data_editor("size", (0.25 * width, 0.25 * height))
        editor.get_item(root).apply_meta_data(recursive=True)
        for item in editor.canvas.get_all_items():
            editor.canvas.request_update(item)
    gui(set_layout)
    editor.update()
    yield editor
    gui(gui.core_singletons.state_machine_manager.remove_state_machine, editor.state_machine.state_machine_id)


def get_position(editor, state):
    return editor.get_model(state).get_meta_data_editor()["rel_pos"]


def get_size(editor, state):
    return editor.get_model(state).get_meta_data_editor()["size"]


def center(editor, state):
    # beside the name of the state, which has its own item
    return editor.get_point(state, 0.5, 0.75)


def get_point_between(start, end, fraction=0.5):
    return tuple(s + (e - s) * fraction for s, e in zip(start, end))


def test_hover(editor):
    editor.hover(center(editor, editor.a))
    assert editor.hovered_model is editor.get_model(editor.a)
    editor.hover(center(editor, editor.b))
    assert editor.hovered_model is editor.get_model(editor.b)
    editor.hover(center(editor, editor.child))
    assert editor.hovered_model is editor.get_model(editor.child)


def test_select(editor):
    editor.click(center(editor, editor.a))
    assert editor.selection == {editor.a}
    editor.click(center(editor, editor.b))
    assert editor.selection == {editor.b}
    with pressed("Control_L"):
        editor.click(center(editor, editor.c))
        assert editor.selection == {editor.b, editor.c}
        editor.click(center(editor, editor.b))
        assert editor.selection == {editor.c}
    income = editor.a.income
    editor.click(editor.get_port(income))
    assert editor.selection == {income}


def test_select_one_of_several_selected_states(editor):
    editor.click(center(editor, editor.a))
    with pressed("Control_L"):
        editor.click(center(editor, editor.b))
    assert editor.selection == {editor.a, editor.b}
    editor.click(center(editor, editor.a))
    assert editor.selection == {editor.a}


def test_select_with_rubber_band(editor):
    with pressed("Shift_L"):
        editor.drag(editor.get_point(editor.a, -0.1, -0.1), editor.get_point(editor.b, 1.1, 1.1))
    states = {element for element in editor.selection if element in (editor.a, editor.b, editor.c, editor.h)}
    assert states == {editor.a, editor.b}


def test_move_state(editor):
    start = center(editor, editor.a)
    x, y = get_position(editor, editor.a)
    editor.drag(start, (start[0] + 40, start[1] + 30))
    new_x, new_y = get_position(editor, editor.a)
    assert new_x - x == pytest.approx(40 / editor.zoom, rel=0.1)
    assert new_y - y == pytest.approx(30 / editor.zoom, rel=0.1)
    assert center(editor, editor.a) == pytest.approx((start[0] + 40, start[1] + 30), abs=2)


def test_move_several_states(editor):
    old_positions = [get_position(editor, state) for state in (editor.a, editor.b, editor.c)]
    editor.click(center(editor, editor.a))
    with pressed("Control_L"):
        editor.click(center(editor, editor.b))
    start = center(editor, editor.a)
    editor.drag(start, (start[0] + 20, start[1] + 20))
    positions = [get_position(editor, state) for state in (editor.a, editor.b, editor.c)]
    for old_position, position in zip(old_positions[:2], positions[:2]):
        assert position[0] - old_position[0] == pytest.approx(20 / editor.zoom, rel=0.1)
    assert positions[2] == pytest.approx(old_positions[2])
    assert editor.selection == {editor.a, editor.b}


def test_state_stays_inside_its_parent(editor):
    editor.drag(center(editor, editor.a), editor.get_point(editor.root, 0.02, 0.5))
    x, y = get_position(editor, editor.a)
    assert x >= 0


def test_move_name(editor):
    editor.click(center(editor, editor.a))
    model = editor.get_model(editor.a)
    old_position = model.get_meta_data_editor()["name"]["rel_pos"]
    name = editor.get_item(editor.a).name_view
    start = editor.to_screen(name, name.width / 2, name.height / 2)
    with pressed("Control_L"):
        editor.drag(start, (start[0], start[1] + 15))
    position = model.get_meta_data_editor()["name"]["rel_pos"]
    assert position[1] - old_position[1] == pytest.approx(15 / editor.zoom, rel=0.15)
    assert get_position(editor, editor.a) == editor.get_model(editor.a).get_meta_data_editor()["rel_pos"]


def test_resize_state(editor):
    width, height = get_size(editor, editor.a)
    corner = editor.get_corner(editor.a)
    editor.drag(corner, (corner[0] + 30, corner[1] + 20))
    new_width, new_height = get_size(editor, editor.a)
    assert new_width - width == pytest.approx(30 / editor.zoom, rel=0.1)
    assert new_height - height == pytest.approx(20 / editor.zoom, rel=0.1)


@pytest.mark.parametrize("recursive", [False, True])
def test_resize_state_with_children(editor, recursive):
    size, child_size = get_size(editor, editor.h), get_size(editor, editor.child)
    corner = editor.get_corner(editor.h)
    end = corner[0] + 30, corner[1] + 20
    if recursive:
        with pressed("Control_L"):
            editor.drag(corner, end)
    else:
        editor.drag(corner, end)
    new_size, new_child_size = get_size(editor, editor.h), get_size(editor, editor.child)
    assert new_size[0] > size[0]
    if recursive:
        assert new_child_size[0] / child_size[0] == pytest.approx(new_size[0] / size[0], rel=0.05)
    else:
        assert new_child_size == pytest.approx(child_size)


def test_move_port(editor):
    income = editor.a.income
    start = editor.get_port(income)
    with pressed("Control_L"):
        editor.drag(start, (start[0], start[1] + 20))
    assert editor.get_port(income)[1] - start[1] == pytest.approx(20, abs=3)
    assert not editor.root.transitions


def test_create_transition(editor):
    editor.drag(editor.get_port(editor.a.outcomes[0]), editor.get_port(editor.b.income))
    transition, = editor.root.transitions.values()
    assert (transition.from_state, transition.from_outcome) == (editor.a.state_id, 0)
    assert transition.to_state == editor.b.state_id


def test_set_start_state(editor):
    editor.drag(editor.get_port(editor.root.income), editor.get_port(editor.a.income))
    assert editor.root.start_state_id == editor.a.state_id


def test_create_no_transition_on_empty_space(editor):
    """A transition which does not end at a state is connected to the parent state, or not created"""
    outcome = editor.get_port(editor.a.outcomes[0])
    editor.drag(outcome, editor.get_point(editor.root, 0.47, 0.5))
    assert all(transition.to_state in (None, editor.root.state_id) for transition in editor.root.transitions.values())


def test_create_data_flow(editor):
    output, = editor.a.output_data_ports.values()
    input_, = editor.b.input_data_ports.values()
    editor.drag(editor.get_port(output), editor.get_port(input_))
    data_flow, = editor.root.data_flows.values()
    assert (data_flow.from_state, data_flow.from_key) == (editor.a.state_id, output.data_port_id)
    assert (data_flow.to_state, data_flow.to_key) == (editor.b.state_id, input_.data_port_id)


def test_create_data_flow_with_new_port(editor):
    """Releasing a data flow on a state creates a matching port"""
    output, = editor.a.output_data_ports.values()
    editor.drag(editor.get_port(output), center(editor, editor.c))
    new_input, = editor.c.input_data_ports.values()
    assert (new_input.name, new_input.data_type) == ("out", int)
    data_flow, = editor.root.data_flows.values()
    assert data_flow.to_state == editor.c.state_id


def test_modify_transition(editor):
    transition_id = editor.gui(editor.root.add_transition, editor.a.state_id, 0, editor.b.state_id, None)
    editor.update()
    transition = editor.root.transitions[transition_id]

    def get_end():
        # between the state and the last waypoint, as the port itself starts a new transition
        return get_point_between(*editor.get_handles(transition)[-2:])
    editor.drag(get_end(), editor.get_port(editor.h.income))
    assert transition.to_state == editor.h.state_id
    # not connected to a port in the end: nothing changes
    editor.drag(get_end(), editor.get_point(editor.root, 0.47, 0.5))
    assert transition.to_state == editor.h.state_id


def test_add_and_move_waypoint(editor):
    transition_id = editor.gui(editor.root.add_transition, editor.a.state_id, 0, editor.b.state_id, None)
    editor.update()
    transition = editor.root.transitions[transition_id]
    model = editor.get_model(transition)
    handles = editor.get_handles(transition)
    editor.click(get_point_between(handles[1], handles[-2], 0.3))
    assert editor.selection == {transition}
    middle = get_point_between(handles[1], handles[-2])
    editor.drag(middle, (middle[0], middle[1] + 30))
    waypoint, = model.get_meta_data_editor()["waypoints"]
    position = editor.get_handles(transition)[2]
    assert position == pytest.approx((middle[0], middle[1] + 30), abs=3)
    editor.drag(position, (position[0] + 20, position[1]))
    new_waypoint, = model.get_meta_data_editor()["waypoints"]
    assert new_waypoint[0] - waypoint[0] == pytest.approx(20 / editor.zoom, rel=0.15)


def test_zoom(editor):
    position = center(editor, editor.b)
    zoom = editor.zoom
    editor.scroll(position, input_utils.SCROLL_UP, 3)
    assert editor.zoom == pytest.approx(zoom / 0.9 ** 3)
    # the point below the mouse stays at its place
    assert center(editor, editor.b) == pytest.approx(position, abs=1)
    editor.scroll(position, input_utils.SCROLL_DOWN, 3)
    assert editor.zoom == pytest.approx(zoom)


def test_pan(editor):
    zoom = editor.zoom
    start = center(editor, editor.a)
    empty = editor.get_point(editor.root, 0.47, 0.5)
    editor.drag(empty, (empty[0] + 50, empty[1] + 25), input_utils.MIDDLE)
    assert center(editor, editor.a) == pytest.approx((start[0] + 50, start[1] + 25), abs=2)
    assert editor.zoom == pytest.approx(zoom)


def test_zoom_by_dragging(editor):
    zoom = editor.zoom
    start = editor.get_point(editor.root, 0.47, 0.5)
    with pressed("Control_L"):
        editor.drag(start, (start[0], start[1] - 100), input_utils.MIDDLE)
    assert editor.zoom > zoom


def test_context_menu(editor):
    editor.click(center(editor, editor.a))
    editor.click(center(editor, editor.a), input_utils.RIGHT)
    menu = wait_until(editor.get_open_menu)
    assert "Delete" in menu
    input_utils.click(*editor.get_widget_center(menu["Delete"]))
    assert wait_until(lambda: editor.a.state_id not in editor.root.states)
    editor.update()


def test_context_menu_of_library_tree(editor):
    tree = editor.gui.singletons.main_window_controller.get_controller("library_controller").view
    editor.click(editor.get_first_row(tree), input_utils.RIGHT)
    assert any("librar" in label for label in wait_until(editor.get_open_menu) if label)
    input_utils.press_key("Escape")
    input_utils.release_key("Escape")
    assert wait_until(lambda: not editor.get_open_menu())


def test_context_menu_of_state_machine_tree(editor):
    tree = editor.gui.singletons.main_window_controller.get_controller("state_machine_tree_controller").view
    editor.click(editor.get_first_row(tree), input_utils.RIGHT)
    assert "Execution" in wait_until(editor.get_open_menu)
    input_utils.press_key("Escape")
    input_utils.release_key("Escape")
    assert wait_until(lambda: not editor.get_open_menu())


def test_context_menu_of_execution_history(editor):
    editor.gui(editor.root.set_start_state, editor.c)
    editor.gui(editor.root.add_transition, editor.c.state_id, 0, editor.root.state_id, 0)
    engine = editor.gui.core_singletons.state_machine_execution_engine
    editor.gui(engine.start, editor.state_machine.state_machine_id)
    editor.root.join()
    engine.join()
    history = editor.gui.singletons.main_window_controller.get_controller("execution_history_ctrl")
    assert wait_until(lambda: editor.gui(lambda: len(history.history_tree_store)))
    editor.gui(history.history_tree.expand_all)
    editor.click(editor.get_first_row(history.history_tree), input_utils.RIGHT)
    menu = wait_until(editor.get_open_menu)
    assert any("Scoped Data" in label for label in menu if label), menu
    input_utils.press_key("Escape")
    input_utils.release_key("Escape")
    assert wait_until(lambda: not editor.get_open_menu())


def test_context_menu_of_tab(editor):
    editors = editor.gui.singletons.main_window_controller.get_controller("state_machines_editor_ctrl")
    tab = editor.gui(lambda: editors.view["notebook"].get_tab_label(editors.view["notebook"].get_nth_page(0)))
    editor.click(editor.get_widget_center(tab), input_utils.RIGHT)
    menu = wait_until(editor.get_open_menu)
    assert "root" in menu and "New State Machine" in menu
    input_utils.press_key("Escape")
    input_utils.release_key("Escape")
    assert wait_until(lambda: not editor.get_open_menu())
