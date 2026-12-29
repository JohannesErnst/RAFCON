# Copyright (C) 2026 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html

"""Mouse, keyboard and focus events of widgets

GTK 3 passes these events as `Gdk.Event` by signals of the widget, GTK 4 has event controllers instead. Only this module
depends on this difference. All callbacks are called with the widget, the event and the additional arguments of the
connect function, and return True to stop the further handling of the event.
"""

from gi.repository import Gdk

LEFT_BUTTON = 1
MIDDLE_BUTTON = 2
RIGHT_BUTTON = 3


def _get_values(result):
    """Get the values of a method of an event

    The methods of `Gdk.Event` also return whether the event has such a value, those of `Gdk.EventButton` and the other
    special events, which are used for the signals of widgets, do not.
    """
    if not isinstance(result, tuple):
        return (result,)
    return result[1:] if isinstance(result[0], bool) else tuple(result)


class _InputEvent:

    def __init__(self, state):
        self.state = state

    @property
    def is_shift_pressed(self):
        return bool(self.state & Gdk.ModifierType.SHIFT_MASK)

    @property
    def is_control_pressed(self):
        return bool(self.state & Gdk.ModifierType.CONTROL_MASK)


class MouseEvent(_InputEvent):
    """A mouse button was pressed or released or the mouse was moved

    A double click leads to three press events: one for each click and a last one with `is_double_click` set.

    :ivar int button: Number of the mouse button, 0 if the mouse was moved
    :ivar float x: Horizontal position in the widget
    :ivar float y: Vertical position in the widget
    :ivar Gdk.ModifierType state: The modifier keys and mouse buttons, which were pressed before
    :ivar bool is_double_click: Whether the event stands for a double click
    """

    def __init__(self, button, x, y, state, is_double_click=False):
        super(MouseEvent, self).__init__(state)
        self.button = button
        self.x = x
        self.y = y
        self.is_double_click = is_double_click

    @classmethod
    def from_gdk_event(cls, event):
        x, y = _get_values(event.get_coords())
        button = 0 if event.get_event_type() == Gdk.EventType.MOTION_NOTIFY else _get_values(event.get_button())[0]
        return cls(button, x, y, _get_values(event.get_state())[0],
                   event.get_event_type() == Gdk.EventType.DOUBLE_BUTTON_PRESS)

    @property
    def is_left_button_pressed(self):
        return bool(self.state & Gdk.ModifierType.BUTTON1_MASK)

    @property
    def is_middle_button_pressed(self):
        return bool(self.state & Gdk.ModifierType.BUTTON2_MASK)

    def is_click(self, button):
        """Whether the given button was pressed once"""
        return self.button == button and not self.is_double_click

    def is_double_click_of(self, button):
        return self.button == button and self.is_double_click


class ScrollEvent(_InputEvent):
    """The mouse wheel was turned

    :ivar float x: Horizontal position of the mouse in the widget
    :ivar float y: Vertical position of the mouse in the widget
    :ivar int dx: Number of steps to the right, negative for steps to the left
    :ivar int dy: Number of steps down, negative for steps up
    :ivar Gdk.ModifierType state: The modifier keys and mouse buttons, which were pressed before
    """

    STEPS = {
        Gdk.ScrollDirection.LEFT: (-1, 0),
        Gdk.ScrollDirection.RIGHT: (1, 0),
        Gdk.ScrollDirection.UP: (0, -1),
        Gdk.ScrollDirection.DOWN: (0, 1)
    }

    def __init__(self, x, y, dx, dy, state):
        super(ScrollEvent, self).__init__(state)
        self.x = x
        self.y = y
        self.dx = dx
        self.dy = dy

    @classmethod
    def from_gdk_event(cls, event):
        x, y = _get_values(event.get_coords())
        dx, dy = cls.STEPS.get(_get_values(event.get_scroll_direction())[0], (0, 0))
        return cls(x, y, dx, dy, _get_values(event.get_state())[0])


class KeyEvent(_InputEvent):
    """A key was pressed or released

    :ivar int keyval: Value of the key, such as `Gdk.KEY_Tab`
    :ivar Gdk.ModifierType state: The modifier keys, which were pressed before
    """

    def __init__(self, keyval, state):
        super(KeyEvent, self).__init__(state)
        self.keyval = keyval

    @classmethod
    def from_gdk_event(cls, event):
        return cls(_get_values(event.get_keyval())[0], _get_values(event.get_state())[0])

    @property
    def key_name(self):
        return Gdk.keyval_name(self.keyval)


def _connect(widget, signal, event_class, callback, args):
    def on_event(widget, gdk_event, *args):
        if gdk_event.get_event_type() == Gdk.EventType.TRIPLE_BUTTON_PRESS:
            return False
        return bool(callback(widget, event_class.from_gdk_event(gdk_event), *args))
    return widget.connect(signal, on_event, *args)


def connect_mouse_press(widget, callback, *args):
    return _connect(widget, "button-press-event", MouseEvent, callback, args)


def connect_mouse_release(widget, callback, *args):
    return _connect(widget, "button-release-event", MouseEvent, callback, args)


def connect_mouse_motion(widget, callback, *args):
    return _connect(widget, "motion-notify-event", MouseEvent, callback, args)


def connect_scroll(widget, callback, *args):
    return _connect(widget, "scroll-event", ScrollEvent, callback, args)


def connect_key_press(widget, callback, *args):
    return _connect(widget, "key-press-event", KeyEvent, callback, args)


def connect_key_release(widget, callback, *args):
    return _connect(widget, "key-release-event", KeyEvent, callback, args)


def connect_focus_out(widget, callback, *args):
    """Call the callback with the widget, as soon as it loses the keyboard focus"""
    def on_focus_out(widget, gdk_event, *args):
        return bool(callback(widget, *args))
    return widget.connect("focus-out-event", on_focus_out, *args)
