# A machine pass says what happened to a change that passed, not only "passed"

A change that landed was `#2 passed` and one that was ready but not merged was the same bare word. Now a landed change
is `passed: landed on main` and a ready one is `passed: ready, <why it was not merged>` (waiting for a person, held, or
handed to the old queue). `tests/test_mergejob.py` runs a real machine pass and asserts the line; `tests/test_cutover.py`
asserts the ready lines. Putting the bare word back fails both.
