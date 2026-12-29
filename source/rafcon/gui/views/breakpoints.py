from gi.repository import Gtk
from rafcon.design_patterns.mvc.view import View
from rafcon.gui.utils import constants
from rafcon.gui.utils.gtk_utils import append_right_aligned, append_to_box, set_margin
from rafcon.gui.helpers import label


class BreakpointsTreeView(View, Gtk.TreeView):
    """Tree view for displaying breakpoints list"""
    def __init__(self):
        View.__init__(self, parent='breakpoints_treeview')
        Gtk.TreeView.__init__(self)
        self.set_name("breakpoints_tree")
        self['breakpoints_treeview'] = self


class BreakpointsView(View, Gtk.ScrolledWindow):
    """View for breakpoints management"""
    def __init__(self):
        View.__init__(self, parent='breakpoints_vbox')
        Gtk.ScrolledWindow.__init__(self)

        # Create tree view
        breakpoints_tree = BreakpointsTreeView()

        # Create buttons
        refresh_button = Gtk.Button.new_with_label("Refresh")
        set_margin(refresh_button, constants.BUTTON_BORDER_WIDTH)

        remove_button = Gtk.Button.new_with_label("Remove")
        set_margin(remove_button, constants.BUTTON_BORDER_WIDTH)

        remove_all_button = Gtk.Button.new_with_label("Remove All")
        set_margin(remove_all_button, constants.BUTTON_BORDER_WIDTH)

        toggle_all_button = Gtk.ToggleButton.new_with_label("Disable All")
        set_margin(toggle_all_button, constants.BUTTON_BORDER_WIDTH)

        # Button box
        button_box = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 0)
        button_box.add_css_class("widget-toolbar")
        append_right_aligned(button_box, remove_all_button, remove_button, toggle_all_button, refresh_button)

        label.ellipsize_labels_recursively(button_box)

        # Main vbox
        breakpoints_vbox = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
        append_to_box(breakpoints_vbox, self, expand=True)
        append_to_box(breakpoints_vbox, button_box)

        self.set_child(breakpoints_tree)
        self.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)

        # Store references
        self['breakpoints_vbox'] = breakpoints_vbox
        self['breakpoints_view'] = self
        self['breakpoints_tree'] = breakpoints_tree
        self['refresh_button'] = refresh_button
        self['remove_button'] = remove_button
        self['remove_all_button'] = remove_all_button
        self['toggle_all_button'] = toggle_all_button
