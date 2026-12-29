# Copyright (C) 2015-2017 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Franz Steinmetz <franz.steinmetz@dlr.de>
# Lukas Becker <lukas.becker@dlr.de>
# Matthias Buettner <matthias.buettner@dlr.de>
# Rico Belder <rico.belder@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>

from gi.repository import Gtk
from rafcon.design_patterns.mvc.view import View

from rafcon.gui import glade
from rafcon.gui.views.utils.tree import TreeView
import rafcon.gui.helpers.label as gui_helper_label
from rafcon.gui.utils import constants
from rafcon.gui.utils.gtk_utils import append_right_aligned, append_to_box, set_margin


class StateOutcomesTreeView(TreeView):
    def __init__(self):
        super().__init__(builder_filename=glade.get_glade_path('outcome_list_widget.glade'), parent='tree_view')


class StateOutcomesEditorView(View):
    def __init__(self):
        super().__init__(parent='main_frame')

        self.vbox = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
        self.treeView = StateOutcomesTreeView()

        add_button = Gtk.Button(label='Add')
        set_margin(add_button, constants.BUTTON_BORDER_WIDTH)
        add_button.set_size_request(constants.BUTTON_MIN_WIDTH, -1)

        remove_button = Gtk.Button(label='Remove')
        set_margin(remove_button, constants.BUTTON_BORDER_WIDTH)
        remove_button.set_size_request(constants.BUTTON_MIN_WIDTH, -1)

        self['add_button'] = add_button
        self['remove_button'] = remove_button

        self.Hbox = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 0)
        self.Hbox.add_css_class("widget-toolbar")
        append_right_aligned(self.Hbox, self['add_button'], self['remove_button'])

        scrollable = Gtk.ScrolledWindow()
        scrollable.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrollable.set_child(self.treeView.get_parent_widget())
        self.treeView.scrollbar_widget = scrollable

        outcomes_widget_title = gui_helper_label.create_widget_title("OUTCOMES")

        append_to_box(self.vbox, outcomes_widget_title)
        append_to_box(self.vbox, scrollable, expand=True)
        append_to_box(self.vbox, self.Hbox)

        self['main_frame'] = self.vbox
