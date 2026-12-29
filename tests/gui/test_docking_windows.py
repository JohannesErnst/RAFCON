import pytest
import time

from tests import utils as testing_utils
from tests.utils import wait_for_gui
from rafcon.utils import log

logger = log.get_logger(__name__)


def get_stored_window_size(window_name):
    from rafcon.gui.runtime_config import global_runtime_config
    from rafcon.gui.utils import constants
    size = global_runtime_config.get_config_value(window_name.upper() + '_SIZE')
    if not size:
        size = constants.WINDOW_SIZE[window_name.upper()]
    return size


def wait_until(gui, condition, timeout=5):
    """Wait until the condition holds, it is checked in the GUI thread"""
    end_time = time.time() + timeout
    while not gui(condition):
        if time.time() > end_time:
            raise RuntimeError("A timeout occurred")
        time.sleep(0.02)
    gui(wait_for_gui)


def is_shown_with_size(window, size=None, allow_delta=90):
    if not window.get_mapped() or not window.get_width():
        return False
    return size is None or (abs(window.get_width() - size[0]) <= allow_delta and
                            abs(window.get_height() - size[1]) <= allow_delta)


def get_children(widget):
    children = []
    child = widget.get_first_child()
    while child:
        children.append(child)
        child = child.get_next_sibling()
    return children


def assert_pos_equality(pos1, pos2, allow_delta=10):
    # print "assert_pos_equality: abs(pos1 - pos2)", abs(pos1 - pos2)
    assert abs(pos1 - pos2) <= allow_delta


@pytest.mark.unstable
@pytest.mark.parametrize('gui', [{"runtime_config": {
    'MAIN_WINDOW_MAXIMIZED': False,
    'MAIN_WINDOW_SIZE': (1500, 800),
    'MAIN_WINDOW_POS': (0, 0),
    'LEFT_BAR_WINDOW_SIZE': (800, 800),
    'RIGHT_BAR_WINDOW_SIZE': (800, 800),
    'CONSOLE_WINDOW_SIZE': (800, 800),
    'LEFT_BAR_WINDOW_POS': (10, 10),
    'RIGHT_BAR_WINDOW_POS': (10, 10),
    'CONSOLE_WINDOW_POS': (10, 10),
    'LEFT_BAR_HIDDEN': False,
    'RIGHT_BAR_HIDDEN': False,
    'CONSOLE_HIDDEN': False,
    'LEFT_BAR_WINDOW_UNDOCKED': False,
    'RIGHT_BAR_WINDOW_UNDOCKED': False,
    'CONSOLE_WINDOW_UNDOCKED': False
}}], indirect=True, ids=["with fixed runtime config values"])
def test_window_positions(gui):

    from rafcon.gui.runtime_config import global_runtime_config
    main_window_controller = gui.singletons.main_window_controller

    def test_bar(window, window_key):
        window_name = window_key.lower() + "_window"

        undock_button = main_window_controller.view["undock_{}_button".format(window_key.lower())]
        redock_button = getattr(main_window_controller.view, window_name)['redock_button']

        logger.info("undocking...")
        expected_size = get_stored_window_size(window_name)
        gui(undock_button.emit, "clicked")
        wait_until(gui, lambda: is_shown_with_size(window, None if window.is_maximized() else expected_size))
        if gui(window.is_maximized):
            assert global_runtime_config.get_config_value(window_key + "_WINDOW_MAXIMIZED")

        logger.info("resizing...")
        target_size = (1400, 800)
        gui(window.set_default_size, *target_size)
        wait_until(gui, lambda: is_shown_with_size(window, target_size))

        logger.info("docking...")
        gui(redock_button.emit, "clicked")
        wait_until(gui, lambda: not window.get_visible())

        logger.info("undocking...")
        gui(undock_button.emit, "clicked")
        wait_until(gui, lambda: is_shown_with_size(window, target_size))

        logger.info("docking...")
        gui(redock_button.emit, "clicked")
        wait_until(gui, lambda: not window.get_visible())

    print("=> test left_bar_window")
    test_bar(main_window_controller.view.left_bar_window.get_parent_widget(), "LEFT_BAR")
    print("=> test right_bar_window")
    test_bar(main_window_controller.view.right_bar_window.get_parent_widget(), "RIGHT_BAR")
    print("=> test console_window")
    test_bar(main_window_controller.view.console_window.get_parent_widget(), "CONSOLE")
    gui(wait_for_gui)


@pytest.mark.unstable
@pytest.mark.parametrize('gui', [{"runtime_config": {
    'MAIN_WINDOW_MAXIMIZED': False,
    'MAIN_WINDOW_SIZE': (1500, 800),
    'MAIN_WINDOW_POS': (0, 0),
    'LEFT_BAR_DOCKED_POS': 400,
    'RIGHT_BAR_DOCKED_POS': 800,
    'CONSOLE_DOCKED_POS': 600,
    'LEFT_BAR_WINDOW_UNDOCKED': False,
    'RIGHT_BAR_WINDOW_UNDOCKED': False,
    'CONSOLE_WINDOW_UNDOCKED': False,
    'LEFT_BAR_HIDDEN': False,
    'RIGHT_BAR_HIDDEN': False,
    'CONSOLE_HIDDEN': False
}}], indirect=True, ids=["with fixed runtime config values"])
def test_pane_positions(gui):
    from rafcon.gui.runtime_config import global_runtime_config
    from rafcon.gui.utils import constants
    main_window_controller = gui.singletons.main_window_controller

    stored_pane_positions = {}
    for config_id, pan_id in constants.PANE_ID.items():
        default_pos = constants.DEFAULT_PANE_POS[config_id]
        stored_pane_positions[config_id] = global_runtime_config.get_config_value(config_id, default_pos)
        if stored_pane_positions[config_id] is None:
            import logging
            logging.warning("runtime_config-file has missing values?")
            return

    def test_bar(window, window_key):

        undock_button = main_window_controller.view["undock_{}_button".format(window_key.lower())]
        redock_button = getattr(main_window_controller.view, window_key.lower() + "_window")['redock_button']
        container = main_window_controller.view[window_key.lower() + "_container"]
        children = gui(get_children, container)

        gui(undock_button.emit, "clicked")
        wait_until(gui, lambda: is_shown_with_size(window))

        gui(redock_button.emit, "clicked")
        wait_until(gui, lambda: not window.get_visible())
        assert gui(get_children, container) == children, "the order of the widgets has changed"

    # Info: un- and redocking the left bar will change the right bar position;
    # thus, the equality check has to be done directly after un- and redocking the right bar
    print("=> test right_bar_window")
    test_bar(main_window_controller.view.right_bar_window.get_parent_widget(), "RIGHT_BAR")
    gui(wait_for_gui)
    config_id = 'RIGHT_BAR_DOCKED_POS'
    pane_id = constants.PANE_ID['RIGHT_BAR_DOCKED_POS']
    print("check pos of ", config_id, pane_id)
    assert_pos_equality(main_window_controller.view[pane_id].get_position(), stored_pane_positions[config_id], 10)

    print("=> test console_window")
    test_bar(main_window_controller.view.console_window.get_parent_widget(), "CONSOLE")
    gui(wait_for_gui)
    config_id = 'CONSOLE_DOCKED_POS'
    pane_id = constants.PANE_ID['CONSOLE_DOCKED_POS']
    print("check pos of ", config_id, pane_id)
    assert_pos_equality(main_window_controller.view[pane_id].get_position(), stored_pane_positions[config_id], 10)

    print("=> test left_bar_window")
    test_bar(main_window_controller.view.left_bar_window.get_parent_widget(), "LEFT_BAR")
    gui(wait_for_gui)
    config_id = 'LEFT_BAR_DOCKED_POS'
    pane_id = constants.PANE_ID['LEFT_BAR_DOCKED_POS']
    print("check pos of ", config_id, pane_id)
    assert_pos_equality(main_window_controller.view[pane_id].get_position(), stored_pane_positions[config_id], 10)

if __name__ == '__main__':
    test_window_positions(None)
    test_pane_positions(None)
