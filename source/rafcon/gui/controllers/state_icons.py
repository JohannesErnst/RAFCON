# Copyright (C) 2016-2018 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Annika Wollschlaeger <annika.wollschlaeger@dlr.de>
# Franz Steinmetz <franz.steinmetz@dlr.de>
# Lukas Becker <lukas.becker@dlr.de>
# Rico Belder <rico.belder@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>

"""
.. module:: state_icons
   :synopsis: A module that holds the state icon controller with its add-state and drag & drop functionalities.

"""

from gi.repository import Gtk

from rafcon.core.states.barrier_concurrency_state import BarrierConcurrencyState
from rafcon.core.states.execution_state import ExecutionState
from rafcon.core.states.hierarchy_state import HierarchyState
from rafcon.core.states.preemptive_concurrency_state import PreemptiveConcurrencyState
from rafcon.gui.controllers.utils.extended_controller import ExtendedController
from rafcon.gui.helpers.events import connect_drag_source, connect_mouse_motion, connect_mouse_release
from rafcon.utils import log

logger = log.get_logger(__name__)


class StateIconController(ExtendedController):

    def __init__(self, model=None, view=None, shortcut_manager=None):
        ExtendedController.__init__(self, model, view)

        self.shortcut_manager = shortcut_manager

    def register_view(self, view):
        super(StateIconController, self).register_view(view)
        connect_drag_source(self.view, self.on_drag_data_get, self.on_drag_end)
        connect_mouse_release(self.view, self.on_mouse_click)
        connect_mouse_motion(self.view, self.on_mouse_motion)

    def on_drag_data_get(self):
        """dragged state is inserted and its state_id sent to the receiver"""
        import rafcon.gui.helpers.state_machine as gui_helper_state_machine
        return gui_helper_state_machine.add_state_by_drag_and_drop(self._get_state())

    def on_drag_end(self):
        """if the drag is finished, all icons are unselected"""
        self.view.unselect_all()

    def on_mouse_click(self, widget, event):
        """state insertion on mouse click

        :param widget:
        :param MouseEvent event: mouse click event
        """
        import rafcon.gui.helpers.state_machine as gui_helper_state_machine
        if self.view.get_path_at_pos(int(event.x), int(event.y)) is not None \
                and len(self.view.get_selected_items()) > 0:
            return gui_helper_state_machine.insert_state_into_selected_state(self._get_state(), False)

    def on_mouse_motion(self, widget, event):
        """selection on mouse over

        :param widget:
        :param MouseEvent event: mouse motion event
        """
        path = self.view.get_path_at_pos(int(event.x), int(event.y))
        if path is not None:
            self.view.select_path(path)
        else:
            self.view.unselect_all()

    def _get_state(self):
        """get state instance which was clicked on

        :return: State that represents the icon which was clicked on
        :rtype: rafcon.core.states.State
        """

        selected = self.view.get_selected_items()
        if not selected:
            return
        _, state_class, _ = self.view.states[selected[0][0]]
        return state_class()
