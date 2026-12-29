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
# Mahmoud Akl <mahmoud.akl@dlr.de>
# Matthias Buettner <matthias.buettner@dlr.de>
# Rico Belder <rico.belder@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>

from gaphas.guide import Guide, Guides, reset_guides
from gaphas.handlemove import HandleMove, ItemHandleMove
from gaphas.move import ItemMove, Move

from rafcon.gui.mygaphas.items.state import StateView, NameView
from rafcon.utils import log

logger = log.get_logger(__name__)


class GuideMixin(object):
    """Align an item, which is being moved, to the edges of other items"""

    MARGIN = 2

    def get_items_for_guides(self, x_edges, y_edges):
        """Get the items, to which the item can be aligned vertically and horizontally

        These are all items close to one of the edges, which are neither moved nor selected.
        """
        view = self.view
        width, height = view.get_allocated_width(), view.get_allocated_height()
        excluded_items = {self.item} | set(view.canvas.get_all_children(self.item)) | view.selected_items

        def get_items(rectangles):
            return {item for rectangle in rectangles for item in view.get_items_in_rectangle(rectangle)} - excluded_items
        return get_items((x - self.MARGIN, 0, self.MARGIN * 2, height) for x in x_edges), \
            get_items((0, y - self.MARGIN, width, self.MARGIN * 2) for y in y_edges)

    def align(self, x_edges, y_edges):
        """Show guides at the edges of other items close to the passed edges

        :param x_edges: Horizontal positions of the vertical edges in the coordinate system of the view
        :param y_edges: Vertical positions of the horizontal edges in the coordinate system of the view
        :return: The distance to the closest edges
        """
        x_items, y_items = self.get_items_for_guides(x_edges, y_edges)
        i2v = self.view.get_matrix_i2v
        x_guides = {i2v(item).transform_point(x, 0)[0] for item in x_items for x in Guide(item).vertical()}
        y_guides = {i2v(item).transform_point(0, y)[1] for item in y_items for y in Guide(item).horizontal()}
        dx, x_guides = self._find_closest(x_edges, x_guides)
        dy, y_guides = self._find_closest(y_edges, y_guides)
        self.view.guides = Guides(x_guides, y_guides)
        self.view.update_back_buffer()
        return dx, dy

    def _find_closest(self, item_edges, edges):
        distances = [(edge - item_edge, edge) for edge in edges for item_edge in item_edges]
        min_distance = min((abs(distance) for distance, _ in distances), default=None)
        if min_distance is None or min_distance > self.MARGIN:
            return 0, []
        closest = [(distance, edge) for distance, edge in distances if abs(distance) == min_distance]
        return closest[0][0], [edge for _, edge in closest]


class GuidedItemInMotion(GuideMixin, ItemMove):
    """Move the item and align it to other items"""

    def move(self, pos):
        i2v = self.view.get_matrix_i2v(self.item)
        dx, dy = pos[0] - self.last_x, pos[1] - self.last_y
        guide = Guide(self.item)
        x_edges = [i2v.transform_point(x, 0)[0] + dx for x in guide.vertical()]
        y_edges = [i2v.transform_point(0, y)[1] + dy for y in guide.horizontal()]
        dx, dy = self.align(x_edges, y_edges)
        super(GuidedItemInMotion, self).move((pos[0] + dx, pos[1] + dy))

    def stop_move(self, pos):
        super(GuidedItemInMotion, self).stop_move(pos)
        reset_guides(self.view)


class GuidedItemHandleInMotion(GuideMixin, ItemHandleMove):
    """Move a handle and align it to other items"""

    def start_move(self, pos):
        self.last_x, self.last_y = pos

    def move(self, pos):
        dx, dy = self.align([pos[0]], [pos[1]])
        self.move_handle((pos[0] + dx, pos[1] + dy))

    def move_handle(self, pos):
        self.handle.pos = self.view.get_matrix_v2i(self.item).transform_point(*pos)
        self.view.canvas.request_update(self.item)

    def stop_move(self, pos):
        reset_guides(self.view)


class GuidedStateMixin(GuideMixin):

    MARGIN = 5

    def get_items_for_guides(self, x_edges, y_edges):
        states_v = self._get_siblings_and_parent()
        return states_v, states_v

    def _get_siblings_and_parent(self):
        parent_state_v = self.item.parent
        if not parent_state_v:  # The root state cannot be aligned
            return []
        siblings = [child for child in self.view.canvas.get_children(parent_state_v)
                    if isinstance(child, StateView) and child is not self.item]
        return [parent_state_v] + siblings


@Move.register(StateView)
class GuidedStateInMotion(GuidedStateMixin, GuidedItemInMotion):
    def start_move(self, pos):
        if self.item and self.item.model and self.item.model.state.is_root_state:
            return
        super(GuidedStateInMotion, self).start_move(pos)
        self.item.moving = True

    def move(self, pos):
        if not self.item.moving:
            return
        super(GuidedStateInMotion, self).move(pos)
        parent_item = self.item.parent
        if parent_item:    ## e.g. parent_item=root state if I want to move HierarchyState1 inside root stae
            constraint = parent_item.keep_rect_constraints[self.item]
            self.view.canvas.solver.request_resolve_constraint(constraint)

    def stop_move(self, pos):
        super(GuidedStateInMotion, self).stop_move(pos)
        self.item.moving = False


@Move.register(NameView)
class GuidedNameInMotion(GuidedItemInMotion):
    def move(self, pos):
        super(GuidedNameInMotion, self).move(pos)
        parent_item = self.item.parent
        if parent_item:
            constraint = parent_item.keep_rect_constraints[self.item]
            self.view.canvas.solver.request_resolve_constraint(constraint)


@HandleMove.register(NameView)
class GuidedNameHandleInMotion(GuidedItemHandleInMotion):
    pass


@HandleMove.register(StateView)
class GuidedStateHandleInMotion(GuidedStateMixin, GuidedItemHandleInMotion):
    def move(self, pos):
        # ports are not aligned
        if any(port.handle is self.handle for port in self.item.get_all_ports()):
            self.move_handle(pos)
        else:
            super(GuidedStateHandleInMotion, self).move(pos)
