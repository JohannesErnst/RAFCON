from types import MappingProxyType


class WrapperBase:
    """
    The WrapperBase class has the basic functionalities to make an attribute observable.
    """

    # Most objects are never observed, so the collections are created with the first model or observer
    _models = frozenset()
    _observers = MappingProxyType({})

    def __init__(self):
        pass  # do not call the constructors of other base classes

    @property
    def models(self):
        return self._models

    def add_model(self, model, observable):
        """
        Adds a model
        """

        self.__dict__.setdefault('_models', set()).add((model, observable))

    def remove_model(self, model, observable):
        """
        Removes a model
        """

        self.__dict__.setdefault('_models', set()).remove((model, observable))

    def add_observer(self, instance, observable, notify_before_function=None, notify_after_function=None):
        """
        Adds an observer
        """

        self.__dict__.setdefault('_observers', {})[(instance, observable)] = (notify_before_function, notify_after_function)

    def notify_before(self, instance, name, args, kwargs):
        """
        Notifies before the attribute changes
        """

        for (observer, observable), (before_function, after_function) in self._observers.items():
            if observable == name and before_function:
                before_function(instance, args)
        for model, observable in self.models:
            model.notify_before(observable, instance, name, args, kwargs)

    def notify_after(self, instance, name, value, args, kwargs):
        """
        Notifies after the attribute changes
        """

        for (observer, prop_name), (before_function, after_function) in self._observers.items():
            if prop_name == name and after_function:
                after_function(instance, value, args)
        for model, observable in self.models:
            model.notify_after(observable, instance, name, value, args, kwargs)


class Wrapper(WrapperBase):
    """
    The Wrapper class can make an attribute observable.
    """

    # Methods of the wrapped object that notify the models and observers, to be set by the subclasses
    _observable_methods = ()

    @staticmethod
    def _wrapper(name):
        def wrapper(self, *args, **kwargs):
            self.notify_before(self._obj, name, args, kwargs)
            value = getattr(self._obj, name)(*args, **kwargs)
            self.notify_after(self._obj, name, value, args, kwargs)
            return value
        return wrapper

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for method in cls._observable_methods:
            setattr(cls, method, Wrapper._wrapper(method))

    def __init__(self, obj):
        super().__init__()
        self._obj = obj

    def __getattr__(self, name):
        return getattr(self._obj, name)


class IterableWrapper(Wrapper):
    """
    The IterableWrapper class can make an iterable type attribute observable.
    """

    # Python looks up special methods in the class, so they are not covered by __getattr__
    def __eq__(self, other):
        return self._obj.__eq__(other)

    def __ne__(self, other):
        return self._obj.__ne__(other)

    def __ge__(self, other):
        return self._obj.__ge__(other)

    def __gt__(self, other):
        return self._obj.__gt__(other)

    def __le__(self, other):
        return self._obj.__le__(other)

    def __lt__(self, other):
        return self._obj.__lt__(other)

    __hash__ = object.__hash__

    def __iter__(self):
        return iter(self._obj)

    def __len__(self):
        return len(self._obj)

    def __contains__(self, item):
        return item in self._obj

    def __getitem__(self, key):
        return self._obj.__getitem__(key)

    def __setitem__(self, key, value):
        self.notify_before(self._obj, '__setitem__', (key, value), {})
        result = self._obj.__setitem__(key, value)
        self.notify_after(self._obj, '__setitem__', result, (key, value), {})
        return result

    def __delitem__(self, key):
        self.notify_before(self._obj, '__delitem__', (key,), {})
        result = self._obj.__delitem__(key)
        self.notify_after(self._obj, '__delitem__', result, (key,), {})
        return result


class ListWrapper(IterableWrapper):
    """
    The ListWrapper class can make a list attribute observable.
    """

    _observable_methods = ('append', 'clear', 'extend', 'insert', 'pop', 'remove', 'reverse', 'sort')


class SetWrapper(IterableWrapper):
    """
    The SetWrapper class can make a set attribute observable.
    """

    _observable_methods = ('add', 'clear', 'discard', 'pop', 'remove')


class DictWrapper(IterableWrapper):
    """
    The DictWrapper class can make a dict attribute observable.
    """

    _observable_methods = ('clear', 'pop', 'popitem', 'setdefault', 'update')
