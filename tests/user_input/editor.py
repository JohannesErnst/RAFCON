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
        self._place_window()
        self.update()
        assert wait_until(self._show_root_state), "the root state is not in the middle of the editor"

    def update(self):
        """Wait until the editor has handled all events and is drawn"""
        time.sleep(0.05)
        self.gui(self.canvas.update_now)

    def _place_window(self):
        """Move the main window to the corner of the screen and check that the whole editor is on the screen

        RAFCON opens its window at the mouse pointer, so its position depends on the test before.
        """
        window = self.gui(self.view.get_toplevel)
        self.gui(window.move, 0, 0)

        def is_on_screen():
            _, x, y = self.view.get_window().get_origin()
            area, screen = self.view.get_allocation(), window.get_screen()
            return x + area.width <= screen.get_width() and y + area.height <= screen.get_height()
        assert wait_until(lambda: self.gui(is_on_screen)), "the screen is too small, use at least 1920x1080"

    def _show_root_state(self):
        """Show the root state in the middle, as dragging something to the edge of the editor scrolls the view

        :return: Whether the root state is still there after an update, as the size of the editor may change at first
        """
        item = self.canvas.get_view_for_model(self.model.root_state)
        matrix = self.view._matrix

        def get_area():
            """Get the center and the height of the root state and of the editor"""
            area = self.view.get_allocation()
            to_view = self.view.get_matrix_i2v(item)
            return (*to_view.transform_point(item.width / 2, item.height / 2),
                    to_view.transform_distance(item.width, item.height)[1]), (area.width / 2, area.height / 2, area.height)

        def show():
            state, editor = get_area()
            matrix.scale(0.7 * editor[2] / state[2], 0.7 * editor[2] / state[2])
            state, editor = get_area()
            matrix.translate((editor[0] - state[0]) / matrix[0], (editor[1] - state[1]) / matrix[3])
            self.view.request_update((), self.canvas.get_all_items())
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
            _, origin_x, origin_y = self.view.get_window().get_origin()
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

        def get_label(widget):
            if isinstance(widget, Gtk.Label):  # icons are labels as well, with a special font
                return widget.get_text() if any(map(str.isalpha, widget.get_text())) else None
            children = widget.get_children() if isinstance(widget, Gtk.Container) else []
            return next(filter(None, map(get_label, children)), None)

        def find():
            for window in Gtk.Window.list_toplevels():
                menu = window.get_child()
                if isinstance(menu, Gtk.Menu) and menu.get_mapped():
                    return {get_label(item): item for item in menu.get_children()}
        return self.gui(find)

    def get_widget_center(self, widget):
        def calculate():
            _, x, y = widget.get_window().get_origin()
            area = widget.get_allocation()
            if widget.get_has_window():  # otherwise the position is relative to the window of the parent
                area.x = area.y = 0
            return x + area.x + area.width / 2, y + area.y + area.height / 2
        return self.gui(calculate)

    # other widgets

    def get_first_row(self, tree_view):
        """Show the tree view and get the position of its first row"""
        def show():
            from gi.repository import Gtk
            child, parent = tree_view, tree_view.get_parent()
            while parent:
                if isinstance(parent, Gtk.Notebook):
                    parent.set_current_page(parent.page_num(child))
                child, parent = parent, parent.get_parent()

        def calculate():
            _, x, y = tree_view.get_bin_window().get_origin()
            area = tree_view.get_cell_area(tree_view.get_model().get_path(tree_view.get_model().get_iter_first()), None)
            return x + 40, y + area.y + area.height / 2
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
