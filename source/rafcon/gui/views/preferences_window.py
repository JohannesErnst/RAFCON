# Copyright (C) 2016-2017 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Benno Voggenreiter <benno.voggenreiter@dlr.de>
# Franz Steinmetz <franz.steinmetz@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>

from rafcon.design_patterns.mvc.view import View
from rafcon.gui import glade
from rafcon.gui.utils.gtk_utils import set_cell_padding


class PreferencesWindowView(View):
    def __init__(self):
        super().__init__(builder_filename=glade.get_glade_path('preferences_window.glade'), parent='preferences_window')
        for name in ('config_tree_view', 'library_tree_view', 'gui_tree_view', 'shortcut_tree_view'):
            set_cell_padding(self[name])
