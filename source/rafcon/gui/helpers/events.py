# Copyright (C) 2026 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html

"""Mouse, keyboard and focus events of widgets and drag and drop between them

GTK 4 passes these events to event controllers of the widget. All callbacks are called with the widget, the event and
the additional arguments of the connect function, and return True to stop the further handling of the event.
"""

from gi.repository import Gdk, GObject, Gtk

from rafcon.gui.utils.gtk_utils import add_event_controller, get_position_in

LEFT_BUTTON = 1
MIDDLE_BUTTON = 2
RIGHT_BUTTON = 3


# These widgets handle mouse buttons and keys themselves. The callbacks for them have to be called before.
# The same applies to the keys of a window, which are passed to the focused widget.
_WIDGETS_WITH_OWN_GESTURES = (Gtk.TreeView, Gtk.IconView, Gtk.TextView, Gtk.Entry, Gtk.Paned, Gtk.Window)


def _get_position(gdk_event, widget):
    """Get the position of an event in the coordinates of a widget"""
    native = widget.get_native()
    if gdk_event.get_event_type() == Gdk.EventType.SCROLL:  # has no position
        # X11 cannot tell the position of the device of the event, only that of the mouse pointer
        _, x, y, _ = gdk_event.get_surface().get_device_position(gdk_event.get_seat().get_pointer())
        has_position = True
    else:
        has_position, x, y = gdk_event.get_position()
    if not has_position or native is None:
        return 0., 0.
    offset_x, offset_y = native.get_surface_transform()
    return get_position_in(native, x - offset_x, y - offset_y, widget) or (0., 0.)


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
    :ivar Gtk.Widget widget: The widget the position belongs to
    """

    def __init__(self, button, x, y, state, is_double_click=False, widget=None):
        super(MouseEvent, self).__init__(state)
        self.button = button
        self.x = x
        self.y = y
        self.is_double_click = is_double_click
        self.widget = widget

    @classmethod
    def from_gdk_event(cls, gdk_event, controller):
        """Create the events for an event of GTK, these are two for the second click of a double click"""
        widget = controller.get_widget()
        x, y = _get_position(gdk_event, widget)
        state = gdk_event.get_modifier_state()
        if gdk_event.get_event_type() == Gdk.EventType.MOTION_NOTIFY:
            return [cls(0, x, y, state, widget=widget)]
        button = gdk_event.get_button()
        events = [cls(button, x, y, state, widget=widget)]
        if gdk_event.get_event_type() == Gdk.EventType.BUTTON_PRESS and \
                cls._is_second_click(controller, button, x, y, gdk_event.get_time()):
            events.append(cls(button, x, y, state, is_double_click=True, widget=widget))
        return events

    @staticmethod
    def _is_second_click(controller, button, x, y, time):
        settings = controller.get_widget().get_settings()
        distance = settings.props.gtk_double_click_distance
        last_click = getattr(controller, 'last_click', None)
        if last_click is not None:
            last_button, last_x, last_y, last_time = last_click
            if button == last_button and time - last_time <= settings.props.gtk_double_click_time and \
                    abs(x - last_x) <= distance and abs(y - last_y) <= distance:
                controller.last_click = None  # a third click does not lead to another double click
                return True
        controller.last_click = button, x, y, time
        return False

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

    PIXELS_PER_STEP = 10.  # for touch pads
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
    def from_gdk_event(cls, gdk_event, controller):
        x, y = _get_position(gdk_event, controller.get_widget())
        if gdk_event.get_direction() == Gdk.ScrollDirection.SMOOTH:
            dx, dy = cls._get_steps(gdk_event, controller)
        else:
            dx, dy = cls.STEPS[gdk_event.get_direction()]
        return [cls(x, y, dx, dy, gdk_event.get_modifier_state())]

    @classmethod
    def _get_steps(cls, gdk_event, controller):
        """Get the full steps of a touch pad or a mouse with fine steps, the rest is kept for the next event"""
        dx, dy = gdk_event.get_deltas()
        if gdk_event.get_unit() == Gdk.ScrollUnit.SURFACE:
            dx, dy = dx / cls.PIXELS_PER_STEP, dy / cls.PIXELS_PER_STEP
        rest_x, rest_y = getattr(controller, 'remaining_steps', (0., 0.))
        dx, dy = dx + rest_x, dy + rest_y
        controller.remaining_steps = dx - int(dx), dy - int(dy)
        return int(dx), int(dy)


class KeyEvent(_InputEvent):
    """A key was pressed or released

    :ivar int keyval: Value of the key, such as `Gdk.KEY_Tab`
    :ivar Gdk.ModifierType state: The modifier keys, which were pressed before
    """

    def __init__(self, keyval, state):
        super(KeyEvent, self).__init__(state)
        self.keyval = keyval

    @classmethod
    def from_gdk_event(cls, gdk_event, controller):
        return [cls(gdk_event.get_keyval(), gdk_event.get_modifier_state())]

    @property
    def key_name(self):
        return Gdk.keyval_name(self.keyval)


def _connect(widget, event_types, event_class, callback, args):
    controller = Gtk.EventControllerLegacy()
    if isinstance(widget, _WIDGETS_WITH_OWN_GESTURES):
        # call the callback before the widget handles the event itself, like the signals of GTK 3
        controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

    def on_event(controller, _):
        gdk_event = controller.get_current_event()  # PyGObject passes None instead of the event
        if gdk_event is None or gdk_event.get_event_type() not in event_types:
            return False
        return any([bool(callback(widget, event, *args))
                    for event in event_class.from_gdk_event(gdk_event, controller)])
    controller.connect("event", on_event)
    add_event_controller(widget, controller)
    return controller


def connect_mouse_press(widget, callback, *args):
    return _connect(widget, (Gdk.EventType.BUTTON_PRESS,), MouseEvent, callback, args)


def connect_mouse_release(widget, callback, *args):
    return _connect(widget, (Gdk.EventType.BUTTON_RELEASE,), MouseEvent, callback, args)


def connect_mouse_motion(widget, callback, *args):
    return _connect(widget, (Gdk.EventType.MOTION_NOTIFY,), MouseEvent, callback, args)


def connect_scroll(widget, callback, *args):
    return _connect(widget, (Gdk.EventType.SCROLL,), ScrollEvent, callback, args)


def connect_key_press(widget, callback, *args):
    return _connect(widget, (Gdk.EventType.KEY_PRESS,), KeyEvent, callback, args)


def connect_key_release(widget, callback, *args):
    return _connect(widget, (Gdk.EventType.KEY_RELEASE,), KeyEvent, callback, args)


def connect_focus_in(widget, callback, *args):
    """Call the callback with the widget, as soon as it gets the keyboard focus"""
    controller = Gtk.EventControllerFocus()
    controller.connect("enter", lambda _: callback(widget, *args))
    add_event_controller(widget, controller)
    return controller


def connect_focus_out(widget, callback, *args):
    """Call the callback with the widget, as soon as it loses the keyboard focus"""
    controller = Gtk.EventControllerFocus()
    controller.connect("leave", lambda _: callback(widget, *args))
    add_event_controller(widget, controller)
    return controller


class DraggedData(GObject.Object):
    """Data which is dragged from one widget of RAFCON to another

    :ivar get_data: Function to be called to get the data, when it is dropped
    """

    def __init__(self, get_data=None):
        super(DraggedData, self).__init__()
        self.get_data = get_data


def connect_drag_source(widget, get_data, on_end=None):
    """Allow to drag something from a widget

    :param Gtk.Widget widget: The widget
    :param get_data: Function without arguments, called when the data is dropped, returns the data
    :param on_end: Function without arguments, called when dragging ends
    """
    drag_source = Gtk.DragSource(actions=Gdk.DragAction.COPY)
    # start dragging before the widget selects several of its elements
    drag_source.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    drag_source.connect("prepare", lambda *_: Gdk.ContentProvider.new_for_value(DraggedData(get_data)))
    if on_end:
        drag_source.connect("drag-end", lambda *_: on_end())
    add_event_controller(widget, drag_source)
    return drag_source


def connect_drop_target(widget, on_motion, on_drop):
    """Allow to drop something on a widget

    :param Gtk.Widget widget: The widget
    :param on_motion: Function called with the position of the mouse while something is dragged over the widget
    :param on_drop: Function called with the position of the mouse and the data
    """
    drop_target = Gtk.DropTarget.new(DraggedData.__gtype__, Gdk.DragAction.COPY)

    def handle_motion(_, x, y):
        on_motion(x, y)
        return Gdk.DragAction.COPY

    def handle_drop(_, dragged_data, x, y):
        data = dragged_data.get_data()
        if data is None:
            return False
        on_drop(x, y, data)
        return True
    drop_target.connect("motion", handle_motion)
    drop_target.connect("drop", handle_drop)
    add_event_controller(widget, drop_target)
    return drop_target


def disconnect_events(widget, controller):
    """Stop calling the callback of one of the connect functions

    :param widget: The widget passed to the connect function
    :param controller: The result of the connect function
    """
    if controller.get_widget() is not None:
        widget.remove_controller(controller)
