# Manual checks before a release

The automated tests do not cover how things look, how they behave with a real window manager, and how several parts work together. Go through this list in a normal desktop session, with a state machine such as `source/rafcon/share/rafcon/examples/tutorials/99_bottles_of_beer`. Repeat the sections marked with (W/X) on Wayland and on X11, and the sections marked with (T) with the light and the dark theme.

Write down the RAFCON version, the operating system, the desktop and whether it is Wayland or X11. Compare with the last release in case of doubt.

## Start and windows (W/X)

- [ ] First start with an empty configuration folder: fonts and icons are installed and shown, no errors in the terminal
- [ ] Main window: move, resize, maximize, minimize, full screen (F11) and back
- [ ] Size and position of the window and of the side bars are restored after a restart
- [ ] Undock each side bar and the console, move the window to another monitor, dock it again
- [ ] Hide and show each side bar and the console with their arrow buttons
- [ ] Open tabs are restored after a restart, if enabled in the preferences
- [ ] Close with unsaved changes: the dialog appears, and each of its answers does what it says
- [ ] Kill RAFCON with unsaved changes and start it again: the dialog offers the state machine for recovery

## Appearance (T)

- [ ] Main window, menus, dialogs, tooltips and preferences are readable, no unstyled widgets
- [ ] States, ports, connections, selection and hovering are easy to distinguish in the graphical editor
- [ ] Running, waiting and finished states have the right colours during execution
- [ ] Changing the theme works, after a restart if RAFCON asks for it
- [ ] Display scaling of 100 % and 200 %: text, icons and lines are sharp and not cut off
- [ ] Another language: all texts fit into the widgets

## Libraries

- [ ] Tree: expand, search, tooltips; double click opens the library
- [ ] Context menu: each entry works, including renaming, relocating and deleting (use a copy of a library)
- [ ] Drag a library into the state machine: it is placed below the mouse, inside the state below the mouse
- [ ] Add a library as template
- [ ] Show the content of a library state and hide it again; open the library separately
- [ ] Save a state as library and use it; replace a state by a library
- [ ] Update the used libraries after changing one of them
- [ ] Opening a state machine with a missing library shows a dialog and does not lose data

## Graphical editor (W/X)

- [ ] Zoom from the whole state machine into the innermost state and back: no jumps, no delay, sharp text
- [ ] Zoom and pan with a touchpad
- [ ] Drag to the edge: the view scrolls
- [ ] Drag states from the tool bar into the state machine
- [ ] Context menu of a state, a library state, a scoped variable and of several selected elements: each entry works
- [ ] Move ports around all four corners of a state; the connections follow
- [ ] Undo and redo after moving, connecting, deleting, grouping and pasting restore the exact picture
- [ ] Copy and paste between two state machines; the elements appear below the mouse
- [ ] Data flow mode, showing data flows, transitions, values, aborted and preempted outcomes
- [ ] Search, automatic layout, grid

## State editor

- [ ] Each tab: ports, connections, scoped variables, source, description, semantic data. Add, change and delete an entry
- [ ] Edit names, types and values in the lists with the keyboard only (Tab, Enter, Escape)
- [ ] Invalid values are rejected with a message, the old value stays
- [ ] Change the type of a state; the content is kept where possible
- [ ] Source editor: colours, undo, search, line numbers; Apply and Cancel; a syntax error shows a message
- [ ] Open the script in an external editor, save it there, and it is updated in RAFCON
- [ ] Several states open in tabs, tabs can be pinned and closed

## Execution

- [ ] Start, pause, stop, step into, step over, step out, step backwards
- [ ] Start from, run to and run only the selected state
- [ ] Breakpoints stop the execution and are listed
- [ ] The editor follows the execution and stays usable while states are running
- [ ] An exception in a script is shown in the console, the state gets its aborted outcome
- [ ] Execution history: expand, select, show the data, open the log viewer
- [ ] Dialog libraries (`generic/dialog`): each dialog appears in front, can be used and returns its result
- [ ] Bake a state machine and run the result

## Plugins and other tools

- [ ] `source/rafcon/share/rafcon/examples/plugins/templates` is loaded with `RAFCON_PLUGIN_PATH` and its hooks are called
- [ ] `rafcon_core -o <state machine>` runs without a display
- [ ] Preferences: change a value of each type, change a shortcut, export and import the configuration
- [ ] Global variables: add, change, lock and delete one, also while states are running
