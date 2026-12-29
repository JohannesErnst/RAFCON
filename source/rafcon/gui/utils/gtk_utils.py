# Copyright (C) 2015-2019 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Sebastian Brunner <sebastian.brunner@dlr.de>
# Franz Steinmetz <franz.steinmetz@dlr.de>

"""Small functions for calls that no longer exist in GTK 4 or work differently there"""

from gi.repository import Gdk, Gtk


EVENT_CONTROLLER_NAME = "rafcon"


def parse_accelerator(accelerator):
    """Get the key value and modifier keys of a shortcut such as `<Control>S`, both are 0 if it is not valid"""
    result = Gtk.accelerator_parse(accelerator)
    return result[-2], result[-1]


def get_children(widget):
    """Get all direct children of a widget as list"""
    children = []
    child = widget.get_first_child()
    while child:
        children.append(child)
        child = child.get_next_sibling()
    return children


def append_to_box(box, widget, expand=False, padding=0):
    """Add a widget at the end of a box

    :param Gtk.Box box: The box
    :param Gtk.Widget widget: The widget to be added
    :param bool expand: Whether the widget gets the free space of the box
    :param int padding: Space before and after the widget
    """
    if box.get_orientation() == Gtk.Orientation.HORIZONTAL:
        widget.set_hexpand(expand)
        if padding:
            widget.set_margin_start(padding)
            widget.set_margin_end(padding)
    else:
        widget.set_vexpand(expand)
        if padding:
            widget.set_margin_top(padding)
            widget.set_margin_bottom(padding)
    # An expanding child only gets the free space of its own box. By default, GTK would also expand the box itself.
    if not box.get_hexpand_set():
        box.set_hexpand(False)
    if not box.get_vexpand_set():
        box.set_vexpand(False)
    box.append(widget)


def pack_start_child(paned, widget, resize=True, shrink=False):
    """Set the first child of a `Gtk.Paned` and how it behaves when the size changes"""
    paned.set_start_child(widget)
    paned.set_resize_start_child(resize)
    paned.set_shrink_start_child(shrink)


def pack_end_child(paned, widget, resize=True, shrink=False):
    """Set the second child of a `Gtk.Paned` and how it behaves when the size changes"""
    paned.set_end_child(widget)
    paned.set_resize_end_child(resize)
    paned.set_shrink_end_child(shrink)


def append_right_aligned(box, *widgets):
    """Add widgets at the right end of a horizontal box, in the given order from left to right"""
    for index, widget in enumerate(widgets):
        if index == 0:
            widget.set_hexpand(True)
            widget.set_halign(Gtk.Align.END)
        box.append(widget)


def set_cell_padding(tree_view):
    """Set the space around the cells of a tree view, for which the theme had been responsible in GTK 3"""
    for column in tree_view.get_columns():
        for cell in column.get_cells():
            cell.set_padding(12, 5)


def set_margin(widget, margin):
    """Set the space around a widget"""
    widget.set_margin_start(margin)
    widget.set_margin_end(margin)
    widget.set_margin_top(margin)
    widget.set_margin_bottom(margin)


def remove_from_parent(widget):
    """Remove a widget from its container, does nothing if it has none"""
    parent = widget.get_parent()
    if parent is None:
        return
    if isinstance(parent, Gtk.Paned):
        if parent.get_start_child() is widget:
            parent.set_start_child(None)
        else:
            parent.set_end_child(None)
    elif isinstance(parent, Gtk.Box):
        parent.remove(widget)
    elif hasattr(parent, 'set_child') and parent.get_child() is widget:
        parent.set_child(None)
    else:
        notebook = widget.get_ancestor(Gtk.Notebook)
        page_number = notebook.page_num(widget) if notebook else -1
        if page_number != -1:
            remove_page(notebook, page_number)
        elif isinstance(parent, Gtk.Viewport) and isinstance(parent.get_parent(), Gtk.ScrolledWindow):
            parent.get_parent().set_child(None)
        else:
            widget.unparent()


def add_event_controller(widget, controller):
    """Add an event controller to a widget, which is removed as soon as the widget is destroyed"""
    controller.set_name(EVENT_CONTROLLER_NAME)
    widget.add_controller(controller)


def _release_callbacks(widget):
    """Remove callbacks from a widget and all widgets in it, like `Gtk.Widget.destroy` did in GTK 3

    A widget holds its event controllers and its text buffer and these hold the callbacks. If a callback holds the widget
    as well, neither of them would ever be released.
    """
    for controller in list(widget.observe_controllers()):
        if controller.get_name() == EVENT_CONTROLLER_NAME:
            widget.remove_controller(controller)
    if isinstance(widget, Gtk.TextView):
        widget.set_buffer(type(widget.get_buffer())())  # GTK crashes without a buffer, if it is to be drawn again
    for child in get_children(widget):
        _release_callbacks(child)


def insert_page(notebook, page, tab, page_number=-1):
    """Add a page with its tab to a notebook, at the end by default

    :return: The number of the page
    """
    page_number = notebook.insert_page(page, None, page_number)
    # GTK never releases a tab that is passed to `insert_page`
    notebook.set_tab_label(page, tab)
    return page_number


def remove_page(notebook, page_number):
    """Remove a page from a notebook and destroy its tab"""
    tab = notebook.get_tab_label(notebook.get_nth_page(page_number))
    notebook.remove_page(page_number)
    if tab is not None:
        destroy_widget(tab)


def destroy_widget(widget):
    """Destroy a window or remove any other widget from its container, which destroys it if it is not used otherwise"""
    _release_callbacks(widget)
    if isinstance(widget, Gtk.Window):
        widget.destroy()
    else:
        remove_from_parent(widget)


def get_position_in(widget, x, y, other_widget):
    """Convert a position in a widget to the position in another widget of the same window

    :return: Position in `other_widget` or None if the widgets are not in the same window
    """
    return widget.translate_coordinates(other_widget, x, y)


def contains_position(widget, container, x, y):
    """Check whether a position in a container is within one of the widgets in it"""
    position = get_position_in(container, x, y, widget)
    return position is not None and 0 <= position[0] < widget.get_width() and 0 <= position[1] < widget.get_height()


def get_pointer_position(widget):
    """Get the position of the mouse pointer in the coordinates of a widget"""
    native = widget.get_native()
    surface = native.get_surface() if native else None
    if surface is None:
        return 0, 0
    pointer = widget.get_display().get_default_seat().get_pointer()
    if pointer is None:
        return 0, 0
    _, x, y, _ = surface.get_device_position(pointer)
    offset_x, offset_y = native.get_surface_transform()
    return get_position_in(native, x - offset_x, y - offset_y, widget) or (0, 0)


def get_path_at_pos(tree_view, x, y):
    """Get the row and column of a tree view at a position

    :param x: Horizontal position in the coordinates of the widget, such as that of an event
    :param y: Vertical position in the coordinates of the widget
    :return: Tuple of path, column and position within the cell or None if there is no row
    """
    return tree_view.get_path_at_pos(*tree_view.convert_widget_to_bin_window_coords(int(x), int(y)))


def set_clipboard_text(text):
    Gdk.Display.get_default().get_clipboard().set(text)
