# Copyright (C) 2015-2018 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Franz Steinmetz <franz.steinmetz@dlr.de>
# Matthias Buettner <matthias.buettner@dlr.de>
# Rico Belder <rico.belder@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>

from contextlib import contextmanager
from weakref import ref

from gi.repository import Gdk, GObject, Gtk
from gaphas.geometry import distance_point_point_fast, rectangle_contains
from gaphas.item import Element, Line
from gaphas.view import GtkView
from gaphas.view.scrolling import Scrolling

from rafcon.design_patterns.observer.observer import Observer

from rafcon.gui.helpers import events
from rafcon.gui.mygaphas.items.state import StateView
from rafcon.gui.mygaphas.painter import BoundingBoxPainter
from rafcon.gui.mygaphas.utils.cache.value_cache import ValueCache

DEFAULT_CURSOR = Gdk.CursorType.LEFT_PTR


class ExtendedGtkView(GtkView, Observer):
    """Widget showing a canvas

    The selection and the focus are those of the state machine model. The attributes for the selection, the focus and
    the hovered item are the same as those of `gaphas.selection.Selection`, which is not used here.
    """

    __gsignals__ = {
        "hover-changed": (GObject.SignalFlags.RUN_LAST, None, (GObject.TYPE_PYOBJECT,)),
        "focus-changed": (GObject.SignalFlags.RUN_LAST, None, (GObject.TYPE_PYOBJECT,)),
        "selection-changed": (GObject.SignalFlags.RUN_LAST, None, (GObject.TYPE_PYOBJECT,)),
    }

    hovered_handle = None
    _selection_m = None
    _widget_pos = None

    def __init__(self, graphical_editor_v, state_machine_m, *args):
        self._tool = None
        self._hovered_item = None
        self._is_scrolling = False
        GtkView.__init__(self, *args)
        Observer.__init__(self)
        # With smooth scrolling, GTK 3 ignores the first step of the mouse wheel after the mouse has entered the widget
        self.set_events(self.get_events() & ~Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self._scrolling = Scrolling(self._on_scrolled)
        self.bounding_box_painter = BoundingBoxPainter(self)
        self._selection_m = state_machine_m.selection
        self.value_cache = ValueCache()
        self.observe_model(self._selection_m)
        self.observe_model(state_machine_m.root_state)
        self._graphical_editor = ref(graphical_editor_v)

        for connect, method_name in ((events.connect_mouse_press, "on_button_press"),
                                     (events.connect_mouse_release, "on_button_release"),
                                     (events.connect_mouse_motion, "on_motion_notify"),
                                     (events.connect_scroll, "on_scroll")):
            connect(self, self._on_event, method_name)

    def prepare_destruction(self):
        """Get rid of circular references"""
        self.relieve_model(self._selection_m)
        self._selection_m = None
        self.observable_to_methods.clear()

    @property
    def graphical_editor(self):
        return self._graphical_editor()

    @property
    def canvas(self):
        """The canvas shown by the view, called model in gaphas"""
        return self.model

    @canvas.setter
    def canvas(self, canvas):
        self.model = canvas

    @property
    def tool(self):
        """The tool, which gets all mouse events"""
        return self._tool

    @tool.setter
    def tool(self, tool):
        self._tool = tool
        tool.set_view(self)

    def _on_event(self, widget, event, method_name):
        return bool(self._tool and self._tool.handle(method_name, event))

    def set_cursor(self, cursor):
        """Set the mouse cursor

        :param cursor: The type of the cursor or its name
        """
        window = self.get_window()
        if not window:
            return
        create_cursor = Gdk.Cursor.new_from_name if isinstance(cursor, str) else Gdk.Cursor.new_for_display
        window.set_cursor(create_cursor(self.get_display(), cursor))

    # update

    def request_update(self, items, removed_items=()):
        """Update items as soon as possible

        A change of the position or the zoom of the view does not need an update of the items.
        """
        for item in removed_items:
            if item in self._qtree:
                self._qtree.remove(item)
            if item is self._hovered_item:
                self._hovered_item = None
        for item in items:
            self.canvas.request_update(item)
        if removed_items:
            self.update_back_buffer()

    def update_items(self, items):
        """Called by the canvas after it has updated the items"""
        self.update_bounding_box(items)
        self.update_back_buffer()

    def update_bounding_box(self, items):
        """Calculate the bounding boxes of the items in the coordinate system of the canvas"""
        if not items:
            return
        bounding_boxes = [(item, self._bounding_box_painter.get_bounding_box(item)) for item in items]
        # Resizing the tree is slow, therefore do it only once
        x0 = min(x for _, (x, _, _, _) in bounding_boxes)
        y0 = min(y for _, (_, y, _, _) in bounding_boxes)
        x1 = max(x + width for _, (x, _, width, _) in bounding_boxes)
        y1 = max(y + height for _, (_, y, _, height) in bounding_boxes)
        bounds = x0, y0, x1 - x0, y1 - y0
        if not rectangle_contains(bounds, self._qtree.bounds):
            self._qtree.resize(bounds)
        for item, bounding_box in bounding_boxes:
            self._qtree.add(item, bounding_box)
        self.update_scrolling()

    def queue_draw_item(self, *items):
        """Draw the items again

        :param items: Items that are to be redrawn, including ports
        """
        self.update_back_buffer()

    def queue_draw_area(self, x, y, width, height):
        self.update_back_buffer()

    def zoom(self, factor):
        self._matrix.scale(factor, factor)
        self.update_scroll_limits()

    def update_scroll_limits(self):
        """Adapt the scroll bars to the size of the canvas and of the view

        `update_scrolling` does this later. The view can only be scrolled correctly afterwards.
        """
        self._scrolling.update_adjustments(self.get_allocated_width(), self.get_allocated_height(), self.bounding_box)

    def _on_scrolled(self, matrix):
        self._is_scrolling = True
        self._matrix *= matrix
        self._is_scrolling = False

    def on_matrix_update(self, matrix, old_matrix_values):
        if not self._is_scrolling:
            self.update_scrolling()
        self.update_back_buffer()

    def do_unrealize(self):
        # gaphas would not update the items any more, but they are also needed without a visible editor
        self._back_buffer = None
        Gtk.DrawingArea.do_unrealize(self)

    # items at a position

    def get_handle_at_point(self, pos, distance=6):
        """Find the handle at a position

        :param pos: Position in the coordinate system of the view
        :param distance: Maximum distance in pixels
        :return: The item and its handle or (None, None)
        """
        def find(item):
            v2i = self.get_matrix_v2i(item)
            max_distance = distance_point_point_fast(v2i.transform_distance(0, distance))
            x, y = v2i.transform_point(*pos)
            for handle in item.handles():
                handle_x, handle_y = handle.pos.tuple()
                if handle.movable and abs(handle_x - x) < max_distance and abs(handle_y - y) < max_distance:
                    return handle

        # The focused and the hovered item take precedence
        preferred_items = [item for item in (self.focused_item, self.hovered_item) if isinstance(item, (Element, Line))]
        for item in preferred_items + self._get_items_around(pos, distance):
            handle = find(item)
            if handle:
                return item, handle
        return None, None

    def _get_items_around(self, pos, distance):
        """Get the items with a bounding box close to the position, the uppermost first"""
        rectangle = (pos[0] - distance, pos[1] - distance, distance * 2, distance * 2)
        return list(self.get_items_in_rectangle(rectangle))[::-1]

    def get_port_at_point(self, vpos, distance=10, exclude=None, exclude_port_fun=None):
        """
        Find item with port closest to specified position.

        List of items to be ignored can be specified with `exclude`
        parameter.

        Tuple is returned

        - found item
        - closest, connectable port
        - closest point on found port (in view coordinates)

        :Parameters:
         vpos
            Position specified in view coordinates.
         distance
            Max distance from point to a port (default 10)
         exclude
            Set of items to ignore.
        """
        v2i = self.get_matrix_v2i
        vx, vy = vpos

        max_dist = distance
        port = None
        glue_pos = None
        item = None

        for i in self._get_items_around(vpos, distance):
            if exclude and i in exclude:
                continue
            for p in i.ports():
                if not p.connectable:
                    continue
                if exclude_port_fun and exclude_port_fun(p):
                    continue

                ix, iy = v2i(i).transform_point(vx, vy)
                pg, d = p.glue((ix, iy))
                if d > max_dist:
                    continue

                max_dist = d
                item = i
                port = p

                # transform coordinates from connectable item space to view
                # space
                i2v = self.get_matrix_i2v(i).transform_point
                glue_pos = i2v(*pg)

        return item, port, glue_pos

    def get_state_at_point(self, vpos, distance=10):
        for item in self._get_items_around(vpos, distance):
            if isinstance(item, StateView):
                return item
        return None

    def get_zoom_factor(self):
        """Returns the current zoom factor of the view

        The zoom factor can be read out from the view's matrix. _matrix[0] should be equal _matrix[3]. Index 0 is for
        the zoom in x direction, index 3 for the y direction
        :return: Current zoom factor
        """
        return self._matrix[0]

    def get_items_at_point(self, pos, selected=True, distance=0):
        """ Return the items located at ``pos`` (x, y).

         :param bool selected: if False returns first non-selected item
         :param float distance: Maximum distance to be considered as "at point" (in viewport pixel)
        """
        filtered_items = []
        for item in self._get_items_around(pos, distance):
            if not selected and item in self.selected_items:
                continue  # skip selected items

            v2i = self.get_matrix_v2i(item)
            i2v = self.get_matrix_i2v(item)
            ix, iy = v2i.transform_point(*pos)
            distance_i = item.point(ix, iy)
            distance_v = i2v.transform_distance(distance_i, 0)[0]
            if distance_v <= distance:
                filtered_items.append(item)
        return filtered_items

    @Observer.observe("destruction_signal", signal=True)
    def _on_root_state_destruction(self, root_state_m, signal_name, signal_msg):
        """Ignore future selection changes when state machine is being destroyed"""
        self.relieve_model(root_state_m)

    @Observer.observe("selection_changed_signal", signal=True)
    def _on_selection_changed_externally(self, selection_m, signal_name, signal_msg):
        selected_items = self._get_selected_items()
        previously_selected_items = set(self.canvas.get_view_for_model(model) for model in signal_msg.arg.old_selection)
        affected_items = selected_items ^ previously_selected_items
        self.queue_draw_item(*affected_items)
        self.emit('selection-changed', selected_items)

    @contextmanager
    def _suppress_selection_events(self):
        self.relieve_model(self._selection_m)
        try:
            yield
        finally:
            self.observe_model(self._selection_m)

    def select_item(self, items):
        """ Select an items. This adds `items` to the set of selected items. """
        if not items:
            return
        elif not hasattr(items, "__iter__"):
            items = (items,)
        selection_changed = False
        with self._suppress_selection_events():
            for item in items:
                self.queue_draw_item(item)
                if item is not None and item.model not in self._selection_m:
                    self._selection_m.add(item.model)
                    selection_changed = True
        if selection_changed:
            self.emit('selection-changed', self._get_selected_items())

    def unselect_item(self, item):
        """ Unselect an item. """
        self.queue_draw_item(item)
        if item.model in self._selection_m:
            with self._suppress_selection_events():
                self._selection_m.remove(item.model)
            self.emit('selection-changed', self._get_selected_items())

    def unselect_all(self):
        """ Clearing the selected_item also clears the focused_item. """
        items = self._get_selected_items()
        with self._suppress_selection_events():
            self._selection_m.clear()
        self.queue_draw_item(*items)
        self.emit('selection-changed', self._get_selected_items())

    def _get_selected_items(self):
        """ Return an Item (e.g. StateView) for each model (e.g. StateModel) in the current selection """
        return set(self.canvas.get_view_for_model(model) for model in self._selection_m)

    def handle_new_selection(self, items):
        """ Determines the selection

        The selection is based on the previous selection, the currently pressed keys and the passes newly selected items

        :param items: The newly selected item(s)
        """
        if items is None:
            items = ()
        elif not hasattr(items, "__iter__"):
            items = (items,)
        models = set(item.model for item in items)
        self._selection_m.handle_new_selection(models)

    selected_items = property(_get_selected_items, select_item, unselect_all, "Items selected by the view")

    @Observer.observe("focus_signal", signal=True)
    def _on_focus_changed_externally(self, selection_m, signal_name, signal_msg):
        previous_focus = self.canvas.get_view_for_model(signal_msg.arg.old_focus)
        current_focus = self.canvas.get_view_for_model(signal_msg.arg.new_focus)
        self.queue_draw_item(previous_focus, current_focus)
        self.emit('focus-changed', current_focus)

    def _get_focused_item(self):
        """ Returns the currently focused item """
        focused_model = self._selection_m.focus
        if not focused_model:
            return None
        return self.canvas.get_view_for_model(focused_model)

    def _set_focused_item(self, item):
        """ Sets the focus to the passed item"""
        if not item:
            return self._del_focused_item()

        if item.model is not self._selection_m.focus:
            self.queue_draw_item(item)
            self._selection_m.focus = item.model
            self.emit('focus-changed', item)

    def _del_focused_item(self):
        """ Clears the focus """
        del self._selection_m.focus

    focused_item = property(_get_focused_item, _set_focused_item, _del_focused_item,
                            "The item with focus (receives key events a.o.)")

    @property
    def hovered_item(self):
        """The item directly under the mouse pointer"""
        return self._hovered_item

    @hovered_item.setter
    def hovered_item(self, item):
        if item is not self._hovered_item:
            self._hovered_item = item
            self.queue_draw_item(item)
            self.emit('hover-changed', item)

    def do_configure_event(self, event):
        GtkView.do_configure_event(self, event)

        # Keep position of state machine fixed within the window, also when size of left sidebar changes
        window = self.get_toplevel()
        if window:
            new_widget_pos = self.translate_coordinates(window, 0, 0)
            if self._widget_pos:
                delta_pos = new_widget_pos[0] - self._widget_pos[0], new_widget_pos[1] - self._widget_pos[1]

                self._matrix.translate(-delta_pos[0] / self._matrix[0], -delta_pos[1] / self._matrix[3])
            self._widget_pos = new_widget_pos
