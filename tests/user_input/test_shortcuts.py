"""Every configured shortcut, pressed as real keys"""
import time

import pytest

# noinspection PyUnresolvedReferences
from tests.gui.conftest import gui  # noqa: F401
from tests import input_utils
from tests.user_input.editor import wait_until

pytestmark = [
    pytest.mark.user_input,
    pytest.mark.skipif(not input_utils.is_available(), reason="needs an X server with the XTEST extension"),
]


def get_keys(shortcut):
    """Get the names of the modifiers and the key of a shortcut such as `<Control><Shift>A`"""
    from gi.repository import Gdk, Gtk
    key, modifiers = Gtk.accelerator_parse(shortcut)
    names = {Gdk.ModifierType.CONTROL_MASK: "Control_L", Gdk.ModifierType.SHIFT_MASK: "Shift_L",
             Gdk.ModifierType.MOD1_MASK: "Alt_L"}
    assert key, "{} is not a valid shortcut".format(shortcut)
    return [name for mask, name in names.items() if modifiers & mask], Gdk.keyval_name(key)


def test_all_shortcuts(gui, monkeypatch):  # noqa: F811
    from rafcon.gui.config import global_gui_config
    main_window = gui.singletons.main_window_controller.view.get_parent_widget()
    shortcut_manager = gui.singletons.main_window_controller.shortcut_manager
    # only record the actions: some of them open dialogs or close RAFCON
    triggered = []
    monkeypatch.setattr(shortcut_manager, "trigger_action", lambda action, *args, **kwargs: triggered.append(action) or True)

    x, y = gui(lambda: main_window.get_window().get_origin()[1:])
    input_utils.move(x + 700, y + 20)  # without a window manager, the window below the mouse receives the keys
    time.sleep(0.2)

    missing = []
    shortcuts = global_gui_config.get_config_value("SHORTCUTS")
    assert len(shortcuts) > 50
    for action, action_shortcuts in shortcuts.items():
        for shortcut in action_shortcuts if isinstance(action_shortcuts, list) else [action_shortcuts]:
            modifiers, key = gui(get_keys, shortcut)
            triggered.clear()
            for modifier in modifiers:
                input_utils.press_key(modifier)
            input_utils.tap_key(key)
            for modifier in reversed(modifiers):
                input_utils.release_key(modifier)
            wait_until(lambda: triggered, timeout=1)
            if triggered != [action]:
                missing.append((action, shortcut, list(triggered)))
    assert not missing
