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
# Sebastian Brunner <sebastian.brunner@dlr.de>

from collections import namedtuple
from functools import singledispatch
from gaphas.geometry import distance_line_point, distance_rectangle_point
from gaphas.handlemove import HandleMove, ItemHandleMove
from gaphas.item import Element

from rafcon.gui.mygaphas.segment import Segment
from rafcon.gui.mygaphas.utils import gap_helper
from rafcon.gui.mygaphas.utils.gap_draw_helper import get_side_length_of_resize_handle
from rafcon.gui.mygaphas.items.connection import ConnectionView, TransitionView, DataFlowView, \
    TransitionPlaceholderView, DataFlowPlaceholderView
from rafcon.gui.mygaphas.items.state import StateView, NameView
from rafcon.gui.mygaphas.items.ports import IncomeView, OutcomeView, InputPortView, OutputPortView, \
    ScopedVariablePortView


# Cursors for the handles in the corners of an element, in the order of the handles
CORNER_CURSORS = ("nw-resize", "ne-resize", "se-resize", "sw-resize")

# Target of a connection: a state and one of its ports. The port is None, if there is no suitable port at the position.
ConnectionSink = namedtuple("ConnectionSink", ["item", "port"])


class ItemHandleFinder(object):
    """Deals with the task of finding handles."""

    def __init__(self, item, view):
        self.item = item
        self.view = view

    def get_handle_at_point(self, pos):
        return self.view.get_handle_at_point(pos)


HandleFinder = singledispatch(ItemHandleFinder)


class ItemHandleSelection(object):
    """Deal with selection of the handle."""

    def __init__(self, item, handle, view):
        self.item = item
        self.handle = handle
        self.view = view

    def select(self):
        pass

    def unselect(self):
        pass


HandleSelection = singledispatch(ItemHandleSelection)


@HandleSelection.register(Element)
class ElementHandleSelection(ItemHandleSelection):
    """Shows the direction, in which the size of the element can be changed"""

    def select(self):
        index = self.item.handles().index(self.handle)
        if index < len(CORNER_CURSORS):
            self.view.set_cursor(CORNER_CURSORS[index])

    def unselect(self):
        from rafcon.gui.mygaphas.view import DEFAULT_CURSOR
        self.view.set_cursor(DEFAULT_CURSOR)


@HandleMove.register(ConnectionView)
class ConnectionHandleInMotion(ItemHandleMove):
    """
    Move a handle (role is applied to the handle).
    This class replaces the default one in order to adjust the snap distance in move(). It only moves the handle, the
    tools take care of the connection.
    """

    def move(self, pos):
        """Move the handle to the position or to a port close to it

        :return: The target at this position or None
        """
        self.handle.pos = self.view.get_matrix_v2i(self.item).transform_point(*pos)
        sink = self.glue(pos)
        self.view.canvas.request_update(self.item)
        return sink

    def stop_move(self, pos):
        pass

    def _exclude_port(self, port):
        return False

    def glue(self, pos, distance=None):
        """
        Glue to an item near a specific point.

        Returns a ConnectionSink or None.
        """
        item = self.item
        handle = self.handle
        view = self.view

        if distance is None:
            distance = self.GLUE_DISTANCE

        if not handle.connectable:
            return None

        state_v, port, glue_pos = view.get_port_at_point(pos, distance=distance, exclude=(item,),
                                                         exclude_port_fun=self._exclude_port)

        # check if item and found item can be connected on closest port
        if port is not None:
            assert state_v is not None

            # transform coordinates from view space to the item space and
            # update position of item's handle
            v2i = view.get_matrix_v2i(item).transform_point
            handle.pos = v2i(*glue_pos)
            return ConnectionSink(state_v, port)
        state_v = view.get_state_at_point(pos, distance=distance)
        if state_v is not None:
            return ConnectionSink(state_v, None)
        return None


@HandleMove.register(TransitionView)
@HandleMove.register(TransitionPlaceholderView)
class TransitionHandleInMotion(ConnectionHandleInMotion):

    def _exclude_port(self, port):
        port_v = getattr(port, "port_v", None)
        if not isinstance(port_v, (IncomeView, OutcomeView)):
            return True


@HandleMove.register(DataFlowView)
@HandleMove.register(DataFlowPlaceholderView)
class DataFlowHandleInMotion(ConnectionHandleInMotion):

    def _exclude_port(self, port):
        port_v = getattr(port, "port_v", None)
        if not isinstance(port_v, (InputPortView, OutputPortView, ScopedVariablePortView)):
            return True


class ElementHandleFinder(ItemHandleFinder):
    """Find handles in Elements"""

    def _check_for_resize_handle(self, handle, pos, distance):
        side_length_handle = get_side_length_of_resize_handle(self.view, self.item)

        v2i = self.view.get_matrix_v2i(self.item)
        side_length_handle = v2i.transform_distance(side_length_handle, 0)[0]
        x, y = v2i.transform_point(*pos)

        hx, hy = handle.pos
        max_center_distance = side_length_handle / 2 + distance
        if hx - max_center_distance <= x <= hx + max_center_distance and \
                hy - max_center_distance <= y <= hy + max_center_distance:
            return self.item, handle
        return None, None

    def get_handle_at_point(self, pos, distance=None):
        if not distance:
            distance = 0
        for handle in self.item.handles():
            item, handle = self._check_for_resize_handle(handle, pos, distance)
            if item:
                return item, handle
        return None, None


@HandleFinder.register(StateView)
class StateHandleFinder(ElementHandleFinder):
    """Find handles in StateViews"""
    def get_handle_at_point(self, pos, distance=None):
        if not distance:
            distance = 0
        for handle in self.item.handles():
            port_v = self.item.get_port_for_handle(handle)
            if port_v:  # Either a data port or a logical port
                port_area = port_v.get_port_area(self.view)
                if distance_rectangle_point(port_area, pos) <= distance:
                    return self.item, handle
            else:
                item, handle = self._check_for_resize_handle(handle, pos, distance)
                if item:
                    return item, handle
        return None, None


@HandleFinder.register(NameView)
class NameHandleFinder(ElementHandleFinder):
    """Find handles in NameViews"""
    pass


@HandleFinder.register(ConnectionView)
class SegmentHandleFinder(ItemHandleFinder):
    """
    Find a handle on a line, create a new one if the mouse is located
    between two handles. The position aligns with the points drawn by
    the SegmentPainter.
    """

    def get_handle_at_point(self, pos, split=True):
        view = self.view
        connection_v = view.hovered_item
        handle = None

        end_handles = connection_v.end_handles(include_waypoints=True)
        if len(end_handles) == 4:
            from_handle, from_handle_waypoint, to_handle_waypoint, to_handle = end_handles
            cur_pos = self.view.get_matrix_v2i(connection_v).transform_point(*pos)

            max_distance = connection_v.line_width / 2.

            distance_from_segment, _ = distance_line_point(from_handle.pos.tuple(), from_handle_waypoint.pos.tuple(),
                                                           cur_pos)
            if distance_from_segment < max_distance:
                return connection_v, from_handle

            distance_to_segment, _ = distance_line_point(to_handle.pos.tuple(), to_handle_waypoint.pos.tuple(), cur_pos)
            if distance_to_segment < max_distance:
                return connection_v, to_handle

        if split:
            try:
                segment = Segment(self.item, self.view)
            except TypeError:
                pass
            else:
                handle = segment.split(pos)

        if not handle:
            connection_v, handle = super(SegmentHandleFinder, self).get_handle_at_point(pos)
        return connection_v, handle


@HandleSelection.register(ConnectionView)
class SegmentHandleSelection(ItemHandleSelection):
    """
    In addition to the default behaviour, merge segments if the handle is
    released.
    """

    def unselect(self):
        self.view.canvas.solver.solve()

        item = self.item
        handle = self.handle
        handles = item.handles()

        # don't merge using first or last handle
        if handles[0] is handle or handles[-1] is handle:
            return True

        handle_index = handles.index(handle)
        segment = handle_index - 1

        # cannot merge starting from last segment
        if segment == len(item.ports()) - 1:
            segment = - 1
        assert 0 <= segment < len(item.ports()) - 1

        before = handles[handle_index - 1]
        after = handles[handle_index + 1]
        d, p = distance_line_point(before.pos.tuple(), after.pos.tuple(), handle.pos.tuple())

        # Checks how far the waypoint is from an imaginary line connecting the previous and next way/end point
        # If it is close, the two segments are merged to one
        merge_distance = item.line_width * 4
        if d < merge_distance:
            assert not self.view.canvas.solver.needs_solving
            Segment(item, self.view).merge_segment(segment)
            # update meta data of waypoints
            if isinstance(item, ConnectionView):
                gap_helper.update_meta_data_for_connection_waypoints(self.view.graphical_editor, item, None)

        if handle:
            self.view.canvas.request_update(item)


class ItemPaintHovered(object):
    """
    Paints on top of all items, just for the hovered item (see painter.HoveredItemPainter)
    """

    def __init__(self, item, view):
        self.item = item
        self.view = view

    def paint(self, cairo_context, selected):
        pass


PaintHovered = singledispatch(ItemPaintHovered)
