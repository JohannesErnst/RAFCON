from gi.repository import Gtk


class _SignalHandlers:
    """Handlers of the signals in a UI file, which are looked up when the signal is emitted

    `Gtk.Builder` needs the handlers when it loads the file, but `View.connect_signals` is called later.
    """

    def __init__(self):
        self.callbacks = {}

    def __getattr__(self, name):
        def call_handlers(*args):
            callbacks = self.callbacks.get(name, ())
            for callback in callbacks if isinstance(callbacks, (list, tuple)) else (callbacks,):
                callback(*args)
        return call_handlers


class View:
    """
    The View class of the MVC pattern. It holds the widgets and allows the users to connect the signals of the widgets to
    the custom callbacks.
    """

    def __init__(self, builder_filename=None, parent=None):
        self._widgets = {}
        # 'Gtk.Builder' takes 'builder_filename' as the argument and creates all the widgets automatically
        self._builder = builder_filename
        self._parent = parent
        if builder_filename is not None:
            self._signal_handlers = _SignalHandlers()
            self._builder = Gtk.Builder(self._signal_handlers)
            self._builder.add_from_file(builder_filename)
            for widget in self._builder.get_objects():
                if isinstance(widget, Gtk.Buildable):
                    name = widget.get_buildable_id()
                    self._widgets[name] = widget
                    if name and isinstance(widget, Gtk.Widget) and widget.get_name() == widget.__gtype__.name:
                        widget.set_name(name)  # used by the theme

    def __getitem__(self, key):
        if key in self._widgets:
            return self._widgets[key]
        elif self._builder is not None:
            obj = self._builder.get_object(key)
            if obj is not None:
                self._widgets[key] = obj
                return obj
        raise KeyError(key)

    def __setitem__(self, key, value):
        self._widgets[key] = value

    def get_parent_widget(self):
        """
        Gets the parent widget
        """

        return self[self._parent]

    def show(self):
        """
        Shows the parent widget
        """

        self.get_parent_widget().set_visible(True)

    def hide(self):
        """
        Hides the parent widget
        """

        self.get_parent_widget().set_visible(False)

    def connect_signals(self, callbacks):
        """
        Connects the signals of the widgets to the custom callbacks
        """

        if self._builder is not None:
            self._signal_handlers.callbacks = callbacks
