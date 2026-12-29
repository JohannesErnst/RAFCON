"""Mouse and keyboard in the lists, trees and tabs beside the graphical editor, used with real events"""
import time

import pytest

# noinspection PyUnresolvedReferences
from tests.gui.conftest import gui  # noqa: F401
from tests import input_utils, utils
from tests.user_input.editor import wait_until
# noinspection PyUnresolvedReferences
from tests.user_input.test_editor_mouse import editor, pressed  # noqa: F401

pytestmark = [
    pytest.mark.user_input,
    pytest.mark.skipif(not input_utils.is_available(), reason="needs an X server with the XTEST extension"),
]


def get_controller(editor, name):  # noqa: F811
    return editor.gui.singletons.main_window_controller.get_controller(name)


def double_click(editor, position):  # noqa: F811
    editor.hover(position)
    time.sleep(1)  # otherwise, GTK counts the clicks together with those before
    for _ in range(2):
        input_utils.press()
        input_utils.release()
    editor.update()


@pytest.fixture
def outcomes(editor):  # noqa: F811
    """The list of outcomes in the state editor of the state a: aborted, preempted, success, first, second"""
    editor.gui(editor.a.add_outcome, "first", 1)
    editor.gui(editor.a.add_outcome, "second", 2)
    editor.gui(editor.model.selection.set, [editor.get_model(editor.a)])
    states_editor = get_controller(editor, "states_editor_ctrl")
    editor.gui(states_editor.activate_state_tab, editor.get_model(editor.a))
    controllers = [page["controller"] for page in states_editor.tabs.values() if page["state_m"].state is editor.a]
    return controllers[0].get_controller("outcomes").oc_list_ctrl


def get_selected_rows(editor, controller):  # noqa: F811
    return editor.gui(lambda: [path[0] for path in controller.tree_view.get_selection().get_selected_rows()[1]])


def test_select_in_list(editor, outcomes):  # noqa: F811
    tree_view = outcomes.tree_view
    editor.click(editor.get_row(tree_view, 1))
    assert get_selected_rows(editor, outcomes) == [1]
    with pressed("Control_L"):
        editor.click(editor.get_row(tree_view, 3))
        assert get_selected_rows(editor, outcomes) == [1, 3]
        editor.click(editor.get_row(tree_view, 1))
        assert get_selected_rows(editor, outcomes) == [3]
    editor.click(editor.get_row(tree_view, 0))
    with pressed("Shift_L"):
        editor.click(editor.get_row(tree_view, 2))
    assert get_selected_rows(editor, outcomes) == [0, 1, 2]


def test_right_click_in_list(editor, outcomes):  # noqa: F811
    editor.click(editor.get_row(outcomes.tree_view, 1))
    editor.click(editor.get_row(outcomes.tree_view, 2), input_utils.RIGHT)
    assert get_selected_rows(editor, outcomes) == [2]


def test_double_click_in_state_machine_tree(editor):  # noqa: F811
    tree = get_controller(editor, "state_machine_tree_controller").view
    path = editor.gui(lambda: tree.get_model().get_path(tree.get_model().get_iter_first()))
    position = editor.get_row(tree)
    editor.gui(tree.collapse_all)
    double_click(editor, position)
    assert editor.gui(tree.row_expanded, path)
    assert editor.model.selection.focus is editor.model.root_state


@pytest.mark.parametrize("gui", [{"libraries": {"generic": utils.LIBRARY_SM_PATH}}], indirect=True)
def test_double_click_in_library_tree(editor):  # noqa: F811
    tree = get_controller(editor, "library_controller").view
    path = editor.gui(lambda: tree.get_model().get_path(tree.get_model().get_iter_first()))
    position = editor.get_row(tree)
    editor.gui(tree.collapse_all)
    double_click(editor, position)
    assert editor.gui(tree.row_expanded, path)
    double_click(editor, position)
    assert not editor.gui(tree.row_expanded, path)


def test_add_state_with_icon(editor):  # noqa: F811
    icons = get_controller(editor, "state_icon_controller").view
    editor.gui(editor.model.selection.set, [editor.model.root_state])
    number_of_states = len(editor.root.states)

    def get_first_icon():
        _, x, y = icons.get_window().get_origin()
        _, area = icons.get_cell_rect(icons.get_model().get_path(icons.get_model().get_iter_first()), None)
        return x + area.x + area.width / 2, y + area.y + area.height / 2
    editor.click(editor.gui(get_first_icon))
    assert wait_until(lambda: len(editor.root.states) == number_of_states + 1)


def test_close_state_machine_with_middle_click(editor):  # noqa: F811
    manager = editor.gui.core_singletons.state_machine_manager
    editor.gui(lambda: setattr(editor.state_machine, "marked_dirty", False))
    editors = get_controller(editor, "state_machines_editor_ctrl")
    tab = editor.gui(lambda: editors.view["notebook"].get_tab_label(editors.view["notebook"].get_nth_page(0)))
    editor.click(editor.get_widget_center(tab), input_utils.MIDDLE)
    assert wait_until(lambda: not manager.state_machines)
    editor.gui(manager.add_state_machine, editor.state_machine)  # expected by the fixture
