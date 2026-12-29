# Copyright (C) 2015-2018 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Annika Wollschlaeger <annika.wollschlaeger@dlr.de>
# Franz Steinmetz <franz.steinmetz@dlr.de>
# Matthias Buettner <matthias.buettner@dlr.de>
# Rico Belder <rico.belder@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>

from collections import OrderedDict
import threading

from gi.repository import GLib
import gaphas.canvas
from gaphas.connections import Connections
from gaphas.item import Element, Line
from gaphas.matrix import Matrix
from gaphas.solver.constraint import ContainsConstraints
from gaphas.solver.variable import EPSILON
import gaphas.solver

from rafcon.utils import log
logger = log.get_logger(__name__)


class Solver(gaphas.solver.Solver):
    """Constraint solver for many constraints

    The solver of gaphas searches in lists of all constraints, whenever a variable changes. This takes too long for
    large state machines. This class behaves in the same way, but uses dictionaries.
    """

    def __init__(self, resolve_limit=16):
        super(Solver, self).__init__(resolve_limit)
        self._marked_cons = OrderedDict()
        self._number_of_requests = {}
        self._containing_constraints = {}

    def _find_containing_constraint(self, constraint):
        while constraint in self._containing_constraints:
            constraint = self._containing_constraints[constraint]
        return constraint

    @staticmethod
    def _get_inner_constraints(constraint):
        return constraint.constraints if isinstance(constraint, ContainsConstraints) else ()

    def add_constraint(self, constraint):
        self._constraints.add(constraint)
        self._marked_cons[constraint] = None
        for inner_constraint in self._get_inner_constraints(constraint):
            self._containing_constraints[inner_constraint] = constraint
        constraint.add_handler(self.request_resolve_constraint)
        return constraint

    def remove_constraint(self, constraint):
        constraint.remove_handler(self.request_resolve_constraint)
        self._constraints.discard(constraint)
        self._marked_cons.pop(constraint, None)
        for inner_constraint in self._get_inner_constraints(constraint):
            self._containing_constraints.pop(inner_constraint, None)
            self._marked_cons.pop(inner_constraint, None)

    def request_resolve_constraint(self, constraint):
        if self._solving:
            number_of_requests = self._number_of_requests.get(constraint, 0)
            if constraint in self._marked_cons or number_of_requests >= self._resolve_limit:
                return
            self._number_of_requests[constraint] = number_of_requests + 1
        self._marked_cons[constraint] = None
        self._marked_cons.move_to_end(constraint)

    def solve(self):
        if self._solving:
            return
        self._solving = True
        try:
            while self._marked_cons:
                constraint, _ = self._marked_cons.popitem(last=False)
                constraint.solve()
                self._notify(constraint)
        finally:
            self._solving = False
            self._number_of_requests.clear()


class MyCanvas(gaphas.canvas.Canvas):

    _core_view_map = None
    _model_view_map = None

    def __init__(self):
        super(MyCanvas, self).__init__()
        self._connections = Connections(Solver())
        self._connections.add_handler(self._on_constraint_solved)
        self._core_view_map = {}
        self._model_view_map = {}
        self._dirty_items = set()
        self._is_updating = False
        self._update_source_id = None
        self._update_lock = threading.Lock()

    def _add_view_maps(self, view):
        model = view.model
        if model.core_element in self._core_view_map:
            raise RuntimeError("Core element is already existing in _core_view_map")
        if model in self._model_view_map:
            raise RuntimeError("Model is already existing in _model_view_map")
        self._core_view_map[model.core_element] = view
        self._model_view_map[model] = view

    def _remove_view_maps(self, view):
        model = view.model
        del self._model_view_map[model]
        # Do not retrieve core element from model, as the model could have already been destroyed
        core_element = list(self._core_view_map.keys())[list(self._core_view_map.values()).index(view)]
        del self._core_view_map[core_element]

    def add(self, item, parent=None, index=None):
        from rafcon.gui.mygaphas.items.state import StateView
        from rafcon.gui.mygaphas.items.connection import ConnectionView, ConnectionPlaceholderView
        if isinstance(item, (StateView, ConnectionView)) and not isinstance(item, ConnectionPlaceholderView):
            self._add_view_maps(item)
        super(MyCanvas, self).add(item, parent, index)
        if isinstance(item, StateView):
            item.setup_canvas()

    def remove(self, item):
        from rafcon.gui.mygaphas.items.state import StateView
        from rafcon.gui.mygaphas.items.connection import ConnectionView, ConnectionPlaceholderView, DataFlowView
        if isinstance(item, (StateView, ConnectionView)) and not isinstance(item, ConnectionPlaceholderView):
            self._remove_view_maps(item)
        # Gtk TODO: fix destruct of gaphas
        try:
            super(MyCanvas, self).remove(item)
        except KeyError as e:
            logger.info("The destruct of gaphas items has to be fixed!")
        self._dirty_items.discard(item)
        item.canvas = None

    def add_port(self, port_v):
        # The LibraryState and its state_copy share the same port core_elements
        if not port_v.parent.is_root_state_of_library:
            self._add_view_maps(port_v)

    def remove_port(self, port_v):
        # The LibraryState and its state_copy share the same port core_elements
        if not port_v.parent.is_root_state_of_library:
            self._remove_view_maps(port_v)

    def exchange_model(self, old_model, new_model):
        view = self._core_view_map[old_model.core_element]
        del self._core_view_map[old_model.core_element]
        del self._model_view_map[old_model]
        self._core_view_map[new_model.core_element] = view
        self._model_view_map[new_model] = view

    def get_all_children(self, item):
        return self._tree.get_all_children(item)

    def get_ancestors(self, item):
        return self._tree.get_ancestors(item)

    def get_matrix_c2i(self, item):
        return self.get_matrix_i2c(item).inverse()

    def get_matrix_i2i(self, from_item, to_item):
        """Get the matrix from the coordinate system of one item to the one of another item

        Between a parent and its child, it is calculated from the current position, also if the canvas has not been
        updated since the last change.
        """
        if self.get_parent(from_item) is to_item:
            return Matrix(*from_item.matrix)
        if self.get_parent(to_item) is from_item:
            return to_item.matrix.inverse()
        return self.get_matrix_i2c(from_item).multiply(self.get_matrix_c2i(to_item))

    # update

    def request_update(self, item):
        """Update the item and its connections as soon as possible

        If the item was moved, all of its children are updated, too.
        """
        self._dirty_items.add(item)
        self.update()

    def update(self):
        """Schedule an update of the items, for which it was requested"""
        with self._update_lock:
            if self._is_updating or self._update_source_id is not None:
                return
            self._update_source_id = GLib.idle_add(self._on_update_scheduled, priority=GLib.PRIORITY_DEFAULT)

    def _on_update_scheduled(self):
        with self._update_lock:
            self._update_source_id = None
        self.update_now()
        return GLib.SOURCE_REMOVE

    def update_now(self):
        """Update the items, for which it was requested

        The matrices of the items are calculated, all constraints are solved and the views get to know the changed items.
        """
        if self._is_updating:
            return
        self._is_updating = True
        changed_items = set()
        try:
            # Constraints and the normalization can change further items. The number of repetitions is limited, as
            # constraints can contradict each other
            for _ in range(10):
                if not self._dirty_items and not self.solver.needs_solving:
                    break
                dirty_items = self._pop_dirty_items()
                changed_items |= dirty_items
                changed_items |= self._update_matrices(dirty_items)
                self.solver.solve()
                for item in dirty_items | self._dirty_items:
                    if item in self._tree._children and self._normalize(item):
                        self._dirty_items.add(item)
            changed_items |= self._pop_dirty_items()
        except Exception:
            logger.exception("Error while updating canvas")
        finally:
            self._is_updating = False
        changed_items = {item for item in changed_items if item in self._tree._children}
        for view in self._registered_views:
            view.update_items(changed_items)
        if self._dirty_items:
            self.update()

    def _pop_dirty_items(self):
        dirty_items, self._dirty_items = self._dirty_items, set()
        return {item for item in dirty_items if item in self._tree._children}

    def _update_matrices(self, items):
        """Calculate the matrices from the items to the canvas

        :return: All items with a new matrix, including the children of the passed items
        """
        changed_items = set()

        def update_matrix(item):
            parent = self._tree.get_parent(item)
            matrix = item.matrix.multiply(parent.matrix_i2c) if parent else item.matrix
            if matrix == item.matrix_i2c:
                return
            item.matrix_i2c.set(*matrix)
            changed_items.add(item)
            for child in self._tree.get_children(item):
                update_matrix(child)

        # parents first, as their matrices are needed for those of the children
        for item in sorted(items, key=lambda item: sum(1 for _ in self._tree.get_ancestors(item))):
            update_matrix(item)
        return changed_items

    @staticmethod
    def _normalize(item):
        """Move the origin of the item to its first handle, without moving the handles on the canvas

        :return: Whether the origin was moved
        """
        x, y = item.handles()[0].pos.tuple()
        if abs(x) <= EPSILON and abs(y) <= EPSILON:  # variables ignore smaller changes
            return False
        item.matrix.translate(x, y)
        for handle in item.handles():
            handle.pos = (handle.pos.x.value - x, handle.pos.y.value - y)
        return True

    def _on_constraint_solved(self, connection):
        self._dirty_items.update(item for item in (connection.item, connection.connected) if item)
        self.update()

    def _update_views(self, dirty_items=(), removed_items=()):
        for view in self._registered_views:
            view.request_update(dirty_items, removed_items)

    def update_root_items(self):
        for root_item in self.get_root_items():
            self.request_update(root_item)
            
    def get_parent(self, item):
        if not isinstance(item, (Element, Line)):  # ports
            return item.parent
        return super(MyCanvas, self).get_parent(item)

    def get_first_view(self):
        """Return first registered view object
        """
        if len(self._registered_views) == 0:
            return None
        return next(iter(self._registered_views))

    def get_view_for_model(self, model):
        """Searches and return the View for the given model

        :param gtkmvc3.ModelMT model: The model of the searched view
        :return: The view for the given model or None if not found
        """
        return self._model_view_map.get(model)

    def get_view_for_core_element(self, core_element, parent_item=None):
        """Searches and returns the View for the given core element

        :param core_element: The core element of the searched view
        :param gaphas.item.Item parent_item: Restrict the search to this parent item
        :return: The view for the given core element or None if not found
        """
        return self._core_view_map.get(core_element)

    def wait_for_update(self, trigger_update=False):
        """Update canvas and handle all events in the gtk queue

        :param bool trigger_update: Whether to call update_now() or not
        """
        if trigger_update:
            self.update_now()

        event = threading.Event()

        # Handle all events from gaphas, but not from rafcon.design_patterns.observer
        # Make use of the priority, which is higher for gaphas then for gtkmvc3
        def priority_handled(event):
            event.set()
        priority = (GLib.PRIORITY_HIGH_IDLE + GLib.PRIORITY_DEFAULT_IDLE) / 2
        # idle_add is necessary here, as we do not want to block the user from interacting with the GUI
        # while gaphas is redrawing
        GLib.idle_add(priority_handled, event, priority=priority)
        while not event.is_set():
            GLib.MainContext.default().iteration(True)

    def resolve_constraint(self, constraints):
        constraints = constraints if hasattr(constraints, "__iter__") else [constraints]
        for constraint in constraints:
            self.solver.request_resolve_constraint(constraint)
        if not self.solver._solving:
            self.solver.solve()

    def resolve_item_constraints(self, item):
        for connection in list(self.connections.get_connections(item=item)):
            if connection.constraint:
                self.solver.request_resolve_constraint(connection.constraint)
        if not self.solver._solving:
            self.solver.solve()


class VariableProjection(object):
    """One coordinate of an `ItemProjection`, which can be used like a variable in constraints"""

    def __init__(self, variable, value, callback):
        self._variable = variable
        self._value = value
        self._callback = callback

    @property
    def strength(self):
        return self._variable.strength

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, value):
        self._value = float(value)
        self._callback(self._value)

    def __float__(self):
        return self._value

    def add_handler(self, handler):
        self._variable.add_handler(handler)

    def remove_handler(self, handler):
        self._variable.remove_handler(handler)


class ItemProjection(object):
    """Project a point of item A into the coordinate system of item B."""

    def __init__(self, point, item_point, item_target):
        self._point = point
        self._item_point = item_point
        self._item_target = item_target

    def _set_pos(self, x, y):
        canvas = self._item_point.canvas
        self._px, self._py = x, y
        self._point.pos = canvas.get_matrix_i2i(self._item_target, self._item_point).transform_point(x, y)
        canvas.request_update(self._item_point)

    @property
    def pos(self):
        """Two variables with the projected position"""
        x, y = self._point
        canvas = self._item_point.canvas
        self._px, self._py = canvas.get_matrix_i2i(self._item_point, self._item_target).transform_point(x, y)
        return (VariableProjection(x, self._px, lambda value: self._set_pos(value, self._py)),
                VariableProjection(y, self._py, lambda value: self._set_pos(self._px, value)))

    def __getitem__(self, key):
        return self.pos[key]

    def __iter__(self):
        return iter(self.pos)
