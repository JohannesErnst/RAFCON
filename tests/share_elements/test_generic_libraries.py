import os
import time

# test environment elements
import pytest
from tests import input_utils
from tests import utils as testing_utils
# noinspection PyUnresolvedReferences
from tests.gui.conftest import gui

# general tool elements
from rafcon.utils import log
logger = log.get_logger(__name__)


def initialize_global_variables():
    import rafcon.gui.singleton as gui_singleton
    gui_singleton.global_variable_manager_model.global_variable_manager.set_variable("global_variable_1", "value1")
    gui_singleton.global_variable_manager_model.global_variable_manager.set_variable("global_variable_2", "value2")


def get_open_dialog():
    """Get the dialog that is open, a position on it and whether Return closes it, as one of its buttons has the focus"""
    from gi.repository import Gtk
    for window in Gtk.Window.list_toplevels():
        if isinstance(window, Gtk.Dialog) and window.get_mapped():
            focused_widget = window.get_focus()
            button_focused = isinstance(focused_widget, Gtk.Button) and not isinstance(focused_widget, Gtk.ToggleButton)
            x, y = 0, 0  # without a window manager, all windows are in the corner of the screen
            return window, (x + 5, y + 5), button_focused
    return None, None, False


def execute_all_generic_libraries_with_keyboard_only(gui):
    """Run a state machine with all libraries and close every dialog with the keyboard

    :return: The titles or class names of the closed dialogs, in the order of their appearance
    """
    from rafcon.core.singleton import state_machine_execution_engine
    menubar_ctrl = gui.singletons.main_window_controller.menu_bar_controller
    gui(
        menubar_ctrl.on_open_activate, None, None,
        testing_utils.get_test_sm_path(os.path.join("unit_test_state_machines", "all_generic_libraries"))
    )
    testing_utils.wait_for_gui()

    gui(menubar_ctrl.on_start_activate, None, None)
    closed_dialogs = []
    end_time = time.time() + 40
    while not state_machine_execution_engine.finished_or_stopped() and time.time() < end_time:
        dialog, position, button_focused = gui(get_open_dialog)
        if dialog is None:
            time.sleep(0.05)
            continue
        if not closed_dialogs or closed_dialogs[-1] is not dialog:
            closed_dialogs.append(dialog)
        # without a window manager, the window under the mouse gets the key events
        input_utils.move(*position)
        input_utils.tap_key('Return' if button_focused else 'Tab', interval=0.1)
    gui(menubar_ctrl.on_stop_activate, None, None)
    return [type(dialog).__name__ for dialog in closed_dialogs]


@pytest.mark.user_input
@pytest.mark.skipif(not input_utils.is_available(), reason="needs an X server with the XTEST extension")
@pytest.mark.timeout(60)
def test_all_generic_libraries_in_a_row(gui):
    gui(initialize_global_variables)
    with pytest.warns(log.RAFCONDeprecationWarning) as deprecations_warnings:
        closed_dialogs = execute_all_generic_libraries_with_keyboard_only(gui)
    print("closed dialogs:", closed_dialogs)
    assert len(closed_dialogs) == 10
    assert len([record for record in deprecations_warnings if record.category is log.RAFCONDeprecationWarning]) == 4


def test_preemption_of_all_state_machines_at_once(gui, caplog):
    gui(initialize_global_variables)
    with pytest.warns(log.RAFCONDeprecationWarning) as deprecations_warnings:
        from rafcon.core.singleton import state_machine_execution_engine, state_machine_manager
        import rafcon.gui.singleton as gui_singleton

        menubar_ctrl = gui_singleton.main_window_controller.get_controller('menu_bar_controller')
        gui(
            menubar_ctrl.on_open_activate, None, None,
            testing_utils.get_test_sm_path(os.path.join("unit_test_state_machines", "all_dialogs_parallel_preempted"))
        )

        gui(menubar_ctrl.on_start_activate, None, None)
        duration_waited = 0.
        period = 0.1
        while not state_machine_execution_engine.finished_or_stopped():
            time.sleep(period)
            duration_waited += period
            if duration_waited > 3.:
                gui(menubar_ctrl.on_stop_activate, None, None)
                raise RuntimeError("The state machine should finish in less then {0}".format(duration_waited))
        print("Run duration of execute_preemption_of_all_state_machines_at_once was: {0}".format(duration_waited))
        assert len([record for record in deprecations_warnings if record.category is log.RAFCONDeprecationWarning]) == 4
        # Two dialogs have outputs. Their preempted states end without output values, except if the dialog is destroyed and
        # writes the values before the state is finished. This is a race, so there can be up to two of these warnings.
        output_warnings = [record for record in caplog.get_records("call")
                           if "The value of output port is 'None'" in record.getMessage()]
        assert len(output_warnings) <= 2
        gui.expected_warnings = len(output_warnings)

if __name__ == '__main__':
    # test_preemption_of_all_state_machines_at_once(None)
    test_all_generic_libraries_in_a_row(None)
    # import pytest
    # pytest.main(['-s', __file__])
