# Copyright (C) 2026 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html

"""Menus consisting of widgets

GTK 4 has no `Gtk.Menu` and `Gtk.MenuItem` any more. Its replacement `Gio.Menu` shows neither the icons of the RAFCON font
nor the shortcuts of actions that are handled by the `ShortcutManager`. The classes of this module offer the methods and
signals of the former GTK classes that RAFCON uses. They can also be used in the UI files.
"""

from gi.repository import Gdk, GLib, GObject, Gtk

from rafcon.gui.utils.gtk_utils import add_event_controller, destroy_widget, get_children, parse_accelerator


class MenuSeparator(Gtk.Separator):
    __gtype_name__ = 'RafconMenuSeparator'


class Menu(Gtk.Popover):
    """A list of menu items, shown by `popup_menu`, as sub menu of a `MenuItem` or by a `MenuBar`"""

    __gtype_name__ = 'RafconMenu'

    def __init__(self, **properties):
        super(Menu, self).__init__(**properties)
        self.add_css_class('menu')
        self.set_has_arrow(False)
        self._open_item = None
        self.set_child(Gtk.Box.new(Gtk.Orientation.VERTICAL, 0))

        key_controller = Gtk.EventControllerKey()
        key_controller.connect('key-pressed', self._on_key_pressed)
        add_event_controller(self, key_controller)
        self.connect('closed', self._on_closed)

    def __iter__(self):
        return iter(self.get_children())

    def get_children(self):
        return get_children(self.get_child())

    def append(self, menu_item):
        self.get_child().append(menu_item)

    def remove(self, menu_item):
        """Remove an item, which cannot be used again"""
        destroy_widget(menu_item)

    @property
    def parent_menu(self):
        """The menu that contains this menu as sub menu, None if there is none"""
        parent = self.get_parent()
        return parent.get_ancestor(Menu) if isinstance(parent, MenuItem) else None

    def show_sub_menu_of(self, menu_item):
        """Show the sub menu of one of the items and hide the one of the item that was used before"""
        if self._open_item is menu_item:
            return
        if self._open_item is not None:
            self._open_item.get_submenu().popdown()
        self._open_item = menu_item if menu_item is not None and menu_item.get_submenu() else None
        if self._open_item is not None:
            self._open_item.get_submenu().popup()

    def close_all(self):
        """Hide this menu and all menus it belongs to"""
        menu = self
        while menu.parent_menu is not None:
            menu = menu.parent_menu
        menu.popdown()

    def _on_closed(self, _):
        self.show_sub_menu_of(None)
        parent_menu = self.parent_menu
        if parent_menu is not None and parent_menu._open_item is self.get_parent():
            parent_menu._open_item = None

    def _move_focus(self, step):
        items = [item for item in self.get_children()
                 if isinstance(item, MenuItem) and item.get_visible() and item.get_sensitive()]
        if not items:
            return
        focused = [index for index, item in enumerate(items) if item.has_focus()]
        index = (focused[0] + step) % len(items) if focused else (0 if step > 0 else -1)
        items[index].grab_focus()

    def _on_key_pressed(self, controller, keyval, keycode, state):
        focused_item = next((item for item in self.get_children() if item.has_focus()), None)
        if keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down):
            self._move_focus(1)
        elif keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up):
            self._move_focus(-1)
        elif keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right) and focused_item is not None and focused_item.get_submenu():
            self.show_sub_menu_of(focused_item)
            focused_item.get_submenu()._move_focus(1)
        elif keyval in (Gdk.KEY_Left, Gdk.KEY_KP_Left) and self.parent_menu is not None:
            parent_item = self.get_parent()
            self.popdown()
            parent_item.grab_focus()
        elif keyval in (Gdk.KEY_Left, Gdk.KEY_KP_Left, Gdk.KEY_Right, Gdk.KEY_KP_Right) \
                and self.get_ancestor(MenuBar) is not None:
            self.get_ancestor(MenuBar).show_next_menu(1 if keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right) else -1)
        elif keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space) and focused_item is not None:
            focused_item.activate_item()
        else:
            return False
        return True


class MenuItem(Gtk.Box):
    """An item of a menu or menu bar with icon, text and the shortcut of its action

    The signal `activate` is emitted if the item is chosen, the signal `select` before its sub menu is shown.
    """

    __gtype_name__ = 'RafconMenuItem'
    __gsignals__ = {
        'activate': (GObject.SignalFlags.RUN_FIRST, None, ()),
        'select': (GObject.SignalFlags.RUN_FIRST, None, ())
    }

    def __init__(self, label='', **properties):
        super(MenuItem, self).__init__(**properties)
        self._submenu = None
        self._icon_label = Gtk.Label(css_classes=['menu-icon'])
        self._text_label = Gtk.Label(xalign=0, hexpand=True, use_underline=True)
        self._accelerator_label = Gtk.Label(css_classes=['accelerator'])
        self._arrow = Gtk.Image(icon_name='pan-end-symbolic', visible=False)
        for widget in (self._icon_label, self._text_label, self._accelerator_label, self._arrow):
            self.append(widget)
        self.set_focusable(True)
        self._text_label.set_mnemonic_widget(self)
        self.set_label(label)

        click_gesture = Gtk.GestureClick()
        click_gesture.connect('released', self._on_released)
        add_event_controller(self, click_gesture)
        motion_controller = Gtk.EventControllerMotion()
        motion_controller.connect('enter', self._on_enter)
        add_event_controller(self, motion_controller)
        self.connect('mnemonic-activate', self._on_mnemonic_activate)
        self.connect('notify::parent', MenuItem._update_submenu)

    @GObject.Property(type=str, default='')
    def label(self):
        return self.get_label()

    @label.setter
    def label(self, text):
        self.set_label(text)

    @GObject.Property(type=Gtk.Widget)
    def submenu(self):
        return self.get_submenu()

    @submenu.setter
    def submenu(self, menu):
        self.set_submenu(menu)

    @property
    def icon_label(self):
        return self._icon_label

    def get_label(self):
        """Get the text without the underscore that marks the access key"""
        return self._text_label.get_text()

    def set_label(self, text):
        self._text_label.set_text_with_mnemonic(text or '')

    def set_text(self, text):
        """Set the text of the item, underscores in it are shown"""
        self._text_label.set_text(text)

    def set_accelerator(self, accelerator):
        """Show a shortcut in the item

        This is only the text, the shortcut itself is handled by the `ShortcutManager`.

        :param str accelerator: Shortcut such as `<Control>S` or None
        """
        text = ''
        if accelerator:
            text = Gtk.accelerator_get_label(*parse_accelerator(accelerator))
        self._accelerator_label.set_text(text)

    def get_submenu(self):
        return self._submenu

    def set_submenu(self, menu):
        if self._submenu is not None:
            destroy_widget(self._submenu)
        self._submenu = menu
        if menu is not None:
            menu.set_parent(self)
        self._update_submenu()

    def _update_submenu(self, *_):
        """A sub menu is shown right of its item, the menus of a menu bar are shown below"""
        in_menu_bar = isinstance(self.get_parent(), MenuBar)
        self._icon_label.set_visible(not in_menu_bar and not isinstance(self, CheckMenuItem))
        self._text_label.set_hexpand(not in_menu_bar)
        self._accelerator_label.set_visible(not in_menu_bar)
        self._arrow.set_visible(self._submenu is not None and not in_menu_bar)
        if self._submenu is not None:
            self._submenu.set_position(Gtk.PositionType.BOTTOM if in_menu_bar else Gtk.PositionType.RIGHT)
            self._submenu.set_autohide(in_menu_bar)
            self._submenu.set_cascade_popdown(True)
            if in_menu_bar:
                self.set_hexpand(False)  # otherwise, the item expands like the items of its menu
                self._submenu.set_halign(Gtk.Align.START)
            else:
                self._submenu.set_valign(Gtk.Align.START)

    def activate_item(self):
        """Do the same as a click on the item"""
        if not self.is_sensitive():
            return
        if self._submenu is not None:
            menu_bar = self.get_parent()
            if isinstance(menu_bar, MenuBar):
                menu_bar.show_menu_of(self)
            else:
                self.get_ancestor(Menu).show_sub_menu_of(self)
            return
        menu = self.get_ancestor(Menu)
        if menu is not None:
            menu.close_all()
        self.activate()

    def activate(self):
        self.emit('activate')

    def _on_released(self, gesture, n_press, x, y):
        if self.contains(x, y):
            self.activate_item()

    def _on_enter(self, controller, x, y):
        container = self.get_parent()
        if isinstance(container, MenuBar):
            container.on_item_entered(self)
            return
        self.grab_focus()
        menu = self.get_ancestor(Menu)
        if menu is not None:
            menu.show_sub_menu_of(self)

    def _on_mnemonic_activate(self, widget, group_cycling):
        self.activate_item()
        return True


MenuItem.set_css_name('menuitem')


class CheckMenuItem(MenuItem):
    """A menu item which is switched on and off, emits the signal `toggled` on every change"""

    __gtype_name__ = 'RafconCheckMenuItem'
    __gsignals__ = {
        'toggled': (GObject.SignalFlags.RUN_FIRST, None, ())
    }

    def __init__(self, label='', **properties):
        super(CheckMenuItem, self).__init__(label, **properties)
        self._active = False
        self._check = Gtk.CheckButton(can_target=False, can_focus=False, css_classes=['menu-icon'])
        self.insert_child_after(self._check, self._icon_label)
        self._update_submenu()

    def get_active(self):
        return self._active

    def set_active(self, active):
        if bool(active) != self._active:
            self._active = bool(active)
            self._check.set_active(self._active)
            self.emit('toggled')

    def activate(self):
        self.set_active(not self._active)
        self.emit('activate')


CheckMenuItem.set_css_name('menuitem')


class MenuBar(Gtk.Box):
    """The menus of a window, side by side"""

    __gtype_name__ = 'RafconMenuBar'

    def __init__(self, **properties):
        super(MenuBar, self).__init__(**properties)
        self._open_item = None

    def show_menu_of(self, menu_item):
        """Show the menu of an item, the menu that was open before is closed"""
        if self._open_item is menu_item:
            menu_item.get_submenu().popdown()
            return
        if self._open_item is not None:
            self._open_item.get_submenu().popdown()
        menu_item._update_submenu()
        menu_item.emit('select')
        self._open_item = menu_item
        menu_item.add_css_class('selected')
        handler_id = None

        def on_closed(menu):
            menu.disconnect(handler_id)
            menu_item.remove_css_class('selected')
            if self._open_item is menu_item:
                self._open_item = None
        handler_id = menu_item.get_submenu().connect('closed', on_closed)
        menu_item.get_submenu().popup()

    def on_item_entered(self, menu_item):
        """Switch to the menu of the item below the mouse pointer, if a menu is open"""
        if self._open_item is not None and self._open_item is not menu_item:
            self.show_menu_of(menu_item)

    def show_next_menu(self, step):
        items = get_children(self)
        if self._open_item in items:
            self.show_menu_of(items[(items.index(self._open_item) + step) % len(items)])


MenuBar.set_css_name('menubar')


def popup_menu(menu, event):
    """Show a menu at the position of the mouse pointer

    :param Menu menu: The menu to be shown
    :param rafcon.gui.helpers.events.MouseEvent event: The mouse event which opens the menu
    """
    rectangle = Gdk.Rectangle()
    rectangle.x, rectangle.y = int(event.x), int(event.y)
    rectangle.width = rectangle.height = 1
    menu.set_parent(event.widget)
    menu.set_pointing_to(rectangle)
    menu.set_position(Gtk.PositionType.BOTTOM)
    menu.set_halign(Gtk.Align.START)

    def on_closed(menu):
        # the action of the chosen item is called after the menu was closed, thus do not destroy the menu here
        GLib.idle_add(destroy_widget, menu)
    menu.connect('closed', on_closed)
    menu.popup()
