"""Helper to use the graphical editor with the mouse in tests

All access to widgets and to gaphas is in this module, so that the tests themselves do not depend on the GTK version.
"""
import time

from tests import input_utils


def wait_until(condition, timeout=5.):
    """Wait until the condition is fulfilled and return its last value"""
    end = time.time() + timeout
    while True:
        value = condition()
        if value or time.time() > end:
            return value
        time.sleep(0.02)


def get_origin(widget):
    """Get the position of the upper left corner of a widget on the screen

    This assumes that the main window is in the corner of the screen, as GTK 4 does not tell its position.
    """
    from gi.repository import Gdk
    x, y = 0, 0
    while widget:
        native = widget.get_native()
        x_in_native, y_in_native = widget.translate_coordinates(native, 0, 0)
        surface = native.get_surface()
        offset_x, offset_y = native.get_surface_transform()
        x, y = x + x_in_native + offset_x, y + y_in_native + offset_y
        if not isinstance(surface, Gdk.Popup):
            break
        # the position of a menu is relative to the surface of the widget it belongs to
        x, y = x + surface.get_position_x(), y + surface.get_position_y()
        widget = native.get_parent().get_native()
        offset_x, offset_y = widget.get_surface_transform()
        x, y = x - offset_x, y - offset_y
    return x, y


class Editor:
    """The graphical editor of one state machine. Positions are in pixels of the screen"""

    def __init__(self, gui, root_state):
        from rafcon.core.state_machine import StateMachine
        from rafcon.gui.config import global_gui_config
        self.gui = gui
        self.state_machine = StateMachine(root_state)
        # RAFCON would zoom to the root state as soon as it is idle, which may be after the tests have set the zoom
        gui(global_gui_config.set_config_value, "GAPHAS_EDITOR_AUTO_FOCUS_OF_ROOT_STATE", False)
        gui(gui.core_singletons.state_machine_manager.add_state_machine, self.state_machine)
        machine_id = self.state_machine.state_machine_id
        self.model = gui.singletons.state_machine_manager_model.state_machines[machine_id]
        editors = gui.singletons.main_window_controller.get_controller("state_machines_editor_ctrl")
        self.controller = editors.get_controller(machine_id)
        self.view = self.controller.view.editor
        self.canvas = self.controller.canvas
        self._check_window()
        self.update()
        assert wait_until(self._show_root_state), "the root state is not in the middle of the editor"

    def update(self):
        """Wait until the editor has handled all events and is drawn"""
        time.sleep(0.05)
        self.gui(self.canvas.update_now)

    def _check_window(self):
        """Check that the whole editor is on the screen

        GTK 4 cannot move windows. Without a window manager, the main window is in the corner of the screen.
        """
        def is_on_screen():
            x, y = get_origin(self.view)
            screen = self.view.get_display().get_monitors()[0].get_geometry()
            return self.view.get_width() > 0 and x + self.view.get_width() <= screen.width \
                and y + self.view.get_height() <= screen.height
        assert wait_until(lambda: self.gui(is_on_screen)), "the screen is too small, use at least 1920x1080"

    def _show_root_state(self):
        """Show the root state in the middle, as dragging something to the edge of the editor scrolls the view

        :return: Whether the root state is still there after an update, as the size of the editor may change at first
        """
        item = self.canvas.get_view_for_model(self.model.root_state)
        matrix = self.view.matrix

        def get_area():
            """Get the center and the height of the root state and of the editor"""
            width, height = self.view.get_width(), self.view.get_height()
            to_view = self.view.get_matrix_i2v(item)
            return (*to_view.transform_point(item.width / 2, item.height / 2),
                    to_view.transform_distance(item.width, item.height)[1]), (width / 2, height / 2, height)

        def show():
            state, editor = get_area()
            matrix.scale(0.7 * editor[2] / state[2], 0.7 * editor[2] / state[2])
            state, editor = get_area()
            matrix.translate((editor[0] - state[0]) / matrix[0], (editor[1] - state[1]) / matrix[3])
        self.gui(show)
        self.update()
        state, editor = self.gui(get_area)
        return max(abs(state[0] - editor[0]), abs(state[1] - editor[1]), abs(state[2] - 0.7 * editor[2])) < 2

    # models and items

    def get_model(self, core_element):
        """Get the model of a state or of a state element"""
        from rafcon.core.states.state import State
        if isinstance(core_element, State):
            return self.model.get_state_model_by_path(core_element.get_path())
        state_m = self.get_model(core_element.parent)
        elements = [state_m.income] + list(state_m.outcomes) + list(state_m.input_data_ports)
        elements += list(state_m.output_data_ports)
        if hasattr(state_m, "states"):
            elements += list(state_m.scoped_variables) + list(state_m.transitions) + list(state_m.data_flows)
        return next(model for model in elements if model.core_element is core_element)

    def get_item(self, core_element):
        return self.canvas.get_view_for_model(self.get_model(core_element))

    # positions

    def to_screen(self, item, x, y):
        def calculate():
            view_x, view_y = self.view.get_matrix_i2v(item).transform_point(float(x), float(y))
            origin_x, origin_y = get_origin(self.view)
            return origin_x + view_x, origin_y + view_y
        return self.gui(calculate)

    def get_point(self, state, x, y):
        """Get a point of the state, given as fractions of its width and height"""
        item = self.get_item(state)
        return self.to_screen(item, item.width * x, item.height * y)

    def get_port(self, state_element):
        """Get the position of an income, outcome, data port or scoped variable"""
        port = self.canvas.get_view_for_model(self.get_model(state_element))
        return self._get_inner_position(port.parent, *port.handle.pos)

    def get_corner(self, state):
        """Get the position of the handle in the lower right corner"""
        item = self.get_item(state)
        return self._get_inner_position(item, item.width, item.height)

    def _get_inner_position(self, item, x, y):
        """Get the position next to a point on the edge of the item, but still above the item"""
        position = self.to_screen(item, x, y)
        center = self.to_screen(item, item.width / 2, item.height / 2)
        return tuple(p + min(1, max(-1, c - p)) for p, c in zip(position, center))

    def get_handles(self, connection):
        """Get the positions of all handles of a transition or data flow from its origin to its target"""
        item = self.get_item(connection)
        return [self.to_screen(item, *handle.pos) for handle in item.handles()]

    # state of the editor

    @property
    def zoom(self):
        return self.view.get_zoom_factor()

    @property
    def hovered_model(self):
        return getattr(self.view.hovered_item, "model", None)

    @property
    def selection(self):
        """Core elements of the selected models"""
        return {model.core_element for model in self.model.selection.get_all()}

    def get_open_menu(self):
        """Get the labels and widgets of the visible context menu"""
        from gi.repository import Gtk
        from rafcon.gui.helpers.menu import Menu, MenuItem

        def get_descendants(widget):
            child = widget.get_first_child()
            while child:
                yield child
                yield from get_descendants(child)
                child = child.get_next_sibling()

        def find():
            for window in Gtk.Window.list_toplevels():
                for menu in get_descendants(window):
                    if isinstance(menu, Menu) and menu.get_mapped():
                        return {item.get_label(): item for item in menu if isinstance(item, MenuItem)}
        return self.gui(find)

    def get_widget_center(self, widget):
        def calculate():
            x, y = get_origin(widget)
            return x + widget.get_width() / 2, y + widget.get_height() / 2
        return self.gui(calculate)

    # other widgets

    def get_row(self, tree_view, row=0):
        """Show the tree view and get the position of one of its rows at the top level"""
        from gi.repository import Gtk

        def show():
            children, parent = [tree_view], tree_view.get_parent()
            while parent:
                if isinstance(parent, Gtk.Notebook):
                    # the pages are no direct children of the notebook
                    parent.set_current_page(next(parent.page_num(child) for child in children
                                                 if parent.page_num(child) >= 0))
                    children = []
                children.append(parent)
                parent = parent.get_parent()

        def calculate():
            x, y = get_origin(tree_view)
            area = tree_view.get_cell_area(Gtk.TreePath.new_from_indices([row]), None)
            _, area_y = tree_view.convert_bin_window_to_widget_coords(area.x, area.y)
            return x + 40, y + area_y + area.height / 2
        self.gui(show)
        self.update()
        return self.gui(calculate)

    # input

    def hover(self, position):
        """Move the mouse to the position, coming from a point nearby as a real mouse does"""
        input_utils.move(position[0] - 3, position[1] - 3)
        input_utils.move(*position)
        self.update()

    def click(self, position, button=input_utils.LEFT):
        self.hover(position)
        input_utils.press(button)
        input_utils.release(button)
        self.update()

    def drag(self, start, end, button=input_utils.LEFT):
        """Drag from start to end

        The editor remembers the position of the first movement as the start. Move one pixel first and wait, as fast
        movements are combined and would be lost otherwise.
        """
        self.hover(start)
        input_utils.press(button)
        self.update()
        distance = [e - s for s, e in zip(start, end)]
        first_step = [(d > 0) - (d < 0) for d in distance]
        for x, y in [first_step] + [[d * i / 5 for d in distance] for i in range(1, 6)]:
            input_utils.move(start[0] + x, start[1] + y)
            self.update()
        input_utils.release(button)
        self.update()

    def scroll(self, position, direction, count=1):
        self.hover(position)
        input_utils.scroll(*position, direction, count)
        self.update()
