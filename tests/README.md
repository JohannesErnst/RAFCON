## Unit-Tests
This directory contains all code for testing the software with pytest

Simply run the test suite with "py.test" in this or the parent directory. The -v option gives you more details, e.g. also showing passed tests.

### IMPORTANT note

Do not import any rafcon specific modules at the top of a test file!

* if pytest collects the tests it will import those modules
* by importing them, pytest will already create objects
* these created objects will then create problems in multi-threaded gtkmvc Observers
* as for those Observers it is relevant which thread created which objects!

### Tests with a display

The GUI tests need a display. The tests in `user_input` move the real mouse and press keys, so run them in a virtual display:

    Xvfb :99 -screen 0 1600x1000x24 &
    DISPLAY=:99 pytest tests/user_input

### References to RAFCON 2.6.0

* `reference`: compares saved files and the execution of state machines with recorded results. After an intended change, record them again with `python -m tests.reference.reference` and check the difference.
* `performance/benchmark.py`: measures execution, memory, opening and zooming, see the top of the file. The numbers of 2.6.0 are in `performance/benchmark_2.6.0.json`.

What the tests cannot check is listed in `manual_checklist.md`.
