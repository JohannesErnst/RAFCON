"""Mouse and keyboard input for tests

The events are created by the X server (XTEST extension). They take the same way as the input of a user: through GDK, the
widgets and the tools of the graphical editor. This works for every GTK version, as long as GDK uses the X11 backend.

IMPORTANT: The events go to the display in the environment variable DISPLAY. On a desktop, they move the real mouse. Use a
virtual display such as Xvfb instead and do not touch mouse and keyboard while the tests are running.
"""

import ctypes
import ctypes.util
import time

LEFT, MIDDLE, RIGHT, SCROLL_UP, SCROLL_DOWN = 1, 2, 3, 4, 5

STEP_TIME = 0.01

_x11 = None
_xtst = None
_display = None


def _load_library(name):
    path = ctypes.util.find_library(name)
    if path is None:
        raise OSError("The library lib{} is missing".format(name))
    return ctypes.CDLL(path)


def _get_display():
    """Connect to the X server on first use

    :raises OSError: if there is no X server, or if it does not support the XTEST extension
    """
    global _x11, _xtst, _display
    if _display is not None:
        return _display
    _x11 = _load_library("X11")
    _xtst = _load_library("Xtst")
    _x11.XOpenDisplay.restype = ctypes.c_void_p
    _x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    _x11.XFlush.argtypes = [ctypes.c_void_p]
    _x11.XStringToKeysym.restype = ctypes.c_ulong
    _x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
    _x11.XKeysymToKeycode.restype = ctypes.c_ubyte
    _x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    _xtst.XTestQueryExtension.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_int)] * 4
    _xtst.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
    _xtst.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    _xtst.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    display = _x11.XOpenDisplay(None)
    if not display:
        raise OSError("There is no X server to send the input to")
    if not _xtst.XTestQueryExtension(display, *[ctypes.byref(ctypes.c_int()) for _ in range(4)]):
        raise OSError("The X server does not support the XTEST extension")
    _display = display
    return _display


def is_available():
    """Check whether input can be sent, e.g. for `pytest.mark.skipif`"""
    try:
        _get_display()
    except OSError:
        return False
    return True


def move(x, y):
    """Move the mouse to a position on the screen"""
    display = _get_display()
    _xtst.XTestFakeMotionEvent(display, -1, int(round(x)), int(round(y)), 0)
    _x11.XFlush(display)
    time.sleep(STEP_TIME)


def press(button=LEFT):
    display = _get_display()
    _xtst.XTestFakeButtonEvent(display, button, True, 0)
    _x11.XFlush(display)
    time.sleep(STEP_TIME)


def release(button=LEFT):
    display = _get_display()
    _xtst.XTestFakeButtonEvent(display, button, False, 0)
    _x11.XFlush(display)
    time.sleep(STEP_TIME)


def click(x, y, button=LEFT):
    move(x, y)
    press(button)
    release(button)


def scroll(x, y, direction, count=1):
    """Turn the mouse wheel, with `SCROLL_UP` or `SCROLL_DOWN` as direction"""
    move(x, y)
    for _ in range(count):
        press(direction)
        release(direction)


def drag(from_pos, to_pos, button=LEFT, steps=10):
    """Press the button at one position, move to another one in several steps and release the button"""
    move(*from_pos)
    press(button)
    for step in range(1, steps + 1):
        move(*(start + (end - start) * step / steps for start, end in zip(from_pos, to_pos)))
    release(button)


def press_key(name):
    """Press a key given by its X11 name, such as `Return`, `Tab`, `Control_L` or `a`"""
    display = _get_display()
    _xtst.XTestFakeKeyEvent(display, _get_keycode(name), True, 0)
    _x11.XFlush(display)
    time.sleep(STEP_TIME)


def release_key(name):
    display = _get_display()
    _xtst.XTestFakeKeyEvent(display, _get_keycode(name), False, 0)
    _x11.XFlush(display)
    time.sleep(STEP_TIME)


def tap_key(name, count=1, interval=0.0):
    for _ in range(count):
        press_key(name)
        release_key(name)
        time.sleep(interval)


def _get_keycode(name):
    display = _get_display()
    keycode = _x11.XKeysymToKeycode(display, _x11.XStringToKeysym(name.encode()))
    if not keycode:
        raise ValueError("There is no key '{}'".format(name))
    return keycode
