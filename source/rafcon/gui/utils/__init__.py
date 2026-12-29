# Copyright (C) 2014-2017 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Annika Wollschlaeger <annika.wollschlaeger@dlr.de>
# Franz Steinmetz <franz.steinmetz@dlr.de>
# Rico Belder <rico.belder@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>


_running_main_loops = []


def run_main_loop():
    """Run the main loop of the GUI until `quit_main_loop` is called"""
    from gi.repository import GLib
    main_loop = GLib.MainLoop()
    _running_main_loops.append(main_loop)
    try:
        main_loop.run()
    finally:
        _running_main_loops.remove(main_loop)
    if not _running_main_loops:
        _store_clipboard()


def _store_clipboard():
    """Keep copied text available after RAFCON was closed"""
    from gi.repository import Gdk, GLib
    display = Gdk.Display.get_default()
    if display is None or not display.get_clipboard().is_local():
        return
    main_loop = GLib.MainLoop()

    def on_stored(clipboard, result):
        try:
            clipboard.store_finish(result)
        except GLib.Error:
            pass  # there is no clipboard manager
        main_loop.quit()
    display.get_clipboard().store_async(GLib.PRIORITY_DEFAULT, None, on_stored)
    main_loop.run()


def is_main_loop_running():
    return bool(_running_main_loops)


def quit_main_loop(*_):
    """Quit the main loop that was started last, can be used as callback"""
    if _running_main_loops:
        _running_main_loops[-1].quit()


def wait_for_gui():
    """Handle all pending events"""
    from gi.repository import GLib
    main_context = GLib.MainContext.default()
    while main_context.pending():
        main_context.iteration(False)
