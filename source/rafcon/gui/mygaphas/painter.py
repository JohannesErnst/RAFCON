# Copyright (C) 2015-2017 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Franz Steinmetz <franz.steinmetz@dlr.de>
# Matthias Buettner <matthias.buettner@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>

from dataclasses import dataclass

import cairo
from gaphas.guide import GuidePainter
import gaphas.item

from rafcon.gui.config import global_gui_config as gui_config
from rafcon.gui.utils import constants

from rafcon.gui.mygaphas.aspect import PaintHovered, ItemPaintHovered
from rafcon.gui.mygaphas.items.connection import ConnectionView
from rafcon.gui.mygaphas.items.state import StateView, NameView
from rafcon.gui.mygaphas.utils.gap_draw_helper import get_col_rgba, get_side_length_of_resize_handle


@dataclass(frozen=True)
class DrawContext(gaphas.item.DrawContext):
    """Context passed to the draw methods of the items

    :ivar bool draw_all: Whether the bounding box is to be calculated. Items then draw everything contributing to it,
      even if it is too small to be visible, and leave out everything else.
    """
    draw_all: bool = False


class ItemPainter(object):
    """Draws all items"""

    def __init__(self, view):
        self.view = view

    def paint(self, items, cairo_context):
        view = self.view
        selected_items, focused_item, hovered_item = view.selected_items, view.focused_item, view.hovered_item
        for item in items:
            cairo_context.save()
            try:
                cairo_context.set_line_join(cairo.LINE_JOIN_ROUND)
                cairo_context.transform(item.matrix_i2c.to_cairo())
                item.draw(DrawContext(cairo_context, item in selected_items, item is focused_item,
                                      item is hovered_item))
            finally:
                cairo_context.restore()


class BoundingBoxPainter(object):
    """Calculates the bounding boxes of the items"""

    # Size of the item on the recorded surface. Cairo rounds all coordinates to 1/256, which is too much for states
    # nested deeply in their original size.
    RECORDED_SIZE = 1000.

    def __init__(self, view):
        self.view = view

    def get_bounding_box(self, item):
        """Get the bounding box of the item in the coordinate system of the canvas

        :return: x, y, width, height
        """
        positions = [handle.pos.tuple() for handle in item.handles()]
        x0, x1 = min(x for x, _ in positions), max(x for x, _ in positions)
        y0, y1 = min(y for _, y in positions), max(y for _, y in positions)

        scale = self.RECORDED_SIZE / (max(x1 - x0, y1 - y0) or 1.)
        surface = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
        cairo_context = cairo.Context(surface)
        cairo_context.scale(scale, scale)
        cairo_context.translate(-x0, -y0)
        item.draw(DrawContext(cairo_context, item in self.view.selected_items, False, False, draw_all=True))
        x, y, width, height = surface.ink_extents()
        if width and height:
            x0, x1 = min(x0, x0 + x / scale), max(x1, x0 + (x + width) / scale)
            y0, y1 = min(y0, y0 + y / scale), max(y1, y0 + (y + height) / scale)

        x, y = item.matrix_i2c.transform_point(x0, y0)
        return (x, y) + item.matrix_i2c.transform_distance(x1 - x0, y1 - y0)


class CornerHandlePainter(ItemPaintHovered):
    """Base class for drawing corner handles for resize operations
    """

    fill_color = gui_config.gtk_colors['STATE_RESIZE_HANDLE_FILL']
    border_color = gui_config.gtk_colors['STATE_RESIZE_HANDLE_BORDER']

    def _get_handle_side_length(self, item):
        return get_side_length_of_resize_handle(self.view, item)

    def _draw_handles(self, item, cairo, opacity=None):
        view = self.view
        cairo.save()
        i2v = view.get_matrix_i2v(item)
        if not opacity:
            opacity = 1

        side_length = self._get_handle_side_length(item)
        line_width = side_length / constants.BORDER_WIDTH_OUTLINE_WIDTH_FACTOR * 2
        cairo.set_line_width(line_width)

        for index, handle in enumerate(item.handles()):
            if index >= 4:
                break
            # Reset the current transformation
            cairo.identity_matrix()
            # Move to center of handle
            cairo.translate(*i2v.transform_point(*handle.pos))
            cairo.rectangle(-side_length / 2., -side_length / 2., side_length, side_length)
            # Fill
            cairo.set_source_rgba(*get_col_rgba(self.fill_color, opacity=opacity))
            cairo.fill_preserve()
            # Border
            cairo.set_source_rgba(*get_col_rgba(self.border_color, opacity=opacity))
            cairo.stroke()
        cairo.restore()

    def _paint_guides(self, cr):
        # Code copied from gaphas.guide.GuidePainter
        try:
            guides = self.view.guides
        except AttributeError:
            return

        view = self.view
        allocation = view.get_allocation()
        w, h = allocation.width, allocation.height

        cr.save()
        try:
            cr.identity_matrix()
            # a width of 1 is hardly visible when using dashed lines
            cr.set_line_width(2)
            cr.set_dash([4], 1)
            guide_color = gui_config.gtk_colors['GUIDE_COLOR']
            cr.set_source_rgba(*get_col_rgba(guide_color, 0.6))
            for g in guides.vertical:
                cr.move_to(g, 0)
                cr.line_to(g, h)
                cr.stroke()
            for g in guides.horizontal:
                cr.move_to(0, g)
                cr.line_to(w, g)
                cr.stroke()
        finally:
            cr.restore()

    def paint(self, cr, selected):
        if selected:
            self._draw_handles(self.item, cr)
        else:
            # Draw nice opaque handles when hovering a non-selected item:
            self._draw_handles(self.item, cr, opacity=.25)

        self._paint_guides(cr)


@PaintHovered.register(StateView)
class StateCornerHandlePainter(CornerHandlePainter):
    """ Draw corner handles of StateViews """

    fill_color = gui_config.gtk_colors['STATE_RESIZE_HANDLE_FILL']
    border_color = gui_config.gtk_colors['STATE_RESIZE_HANDLE_BORDER']


@PaintHovered.register(NameView)
class NameCornerHandlePainter(CornerHandlePainter):
    """ Draw corner handles of NameViews """

    fill_color = gui_config.gtk_colors['NAME_RESIZE_HANDLE_FILL']
    border_color = gui_config.gtk_colors['NAME_RESIZE_HANDLE_BORDER']


@PaintHovered.register(ConnectionView)
class LineSegmentPainter(ItemPaintHovered):
    """
    This painter draws pseudo-handles on gaphas.item.Line objects. Each
    line can be split by dragging those points, which will result in
    a new handle.

    ConnectHandleTool take care of performing the user
    interaction required for this feature.
    """

    fill_color = gui_config.gtk_colors['TRANSITION_HANDLE_FILL']
    border_color = gui_config.gtk_colors['TRANSITION_HANDLE_BORDER']

    def paint(self, cr, selected):
        view = self.view
        item = self.item
        h = item.handles()
        side_length = get_side_length_of_resize_handle(self.view, item.parent) / 1.5
        for h1, h2 in zip(h[1:-2], h[2:-1]):
            p1, p2 = h1.pos, h2.pos
            cx = (p1.x + p2.x) / 2
            cy = (p1.y + p2.y) / 2
            cr.save()
            cr.set_line_width(self.view.get_zoom_factor() / 4.)
            cr.identity_matrix()
            cr.translate(*view.get_matrix_i2v(item).transform_point(cx, cy))
            cr.rectangle(-side_length / 2., -side_length / 2., side_length, side_length)
            cr.set_source_rgba(*get_col_rgba(self.fill_color))
            cr.fill_preserve()
            cr.set_source_rgba(*get_col_rgba(self.border_color))
            cr.set_line_width(1)
            cr.stroke()
            cr.restore()


class HoveredItemPainter(object):
    """
    This painter allows for drawing on top off all other layers for the
    hovered item.
    """

    def __init__(self, view):
        self.view = view

    def paint(self, items, cairo_context):
        item = self.view.hovered_item
        if item:
            PaintHovered(item, self.view).paint(cairo_context, item in self.view.selected_items)


class FocusedItemPainter(GuidePainter):
    """Draws the guides, if an item has the focus"""

    def paint(self, items, cairo_context):
        if self.view.focused_item:
            super(FocusedItemPainter, self).paint(items, cairo_context)


class ToolPainter(object):
    """Lets the current tool draw on top of all other layers"""

    def __init__(self, view):
        self.view = view

    def paint(self, items, cairo_context):
        if self.view.tool:
            cairo_context.save()
            cairo_context.identity_matrix()
            self.view.tool.draw(cairo_context)
            cairo_context.restore()
