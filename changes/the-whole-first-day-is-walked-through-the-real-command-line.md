### Added
- A walk of the whole first day through the kit's real command line (`tests/test_the_whole_first_day.py`), on a
  synthetic project that holds an older install: the look with an answers file, the owner's yes, and set-up at a
  terminal with and without an answers file, each step asserting what `docs/FIRST-DAY.md` promises. The command runs
  as a child process with a private home, no network, a pseudo-terminal for the owner's commands, stand-ins for the
  model tools, and the tests' in-memory GitHub over a real bare repository (`tests/firstday.py`,
  `tests/firstday_launcher.py`, `tests/firstday_github.py`, `tests/firstday_shapes.py`). Faults the walk found are
  marked as expected failures with their reasons, so the walk is green today and turns red when one is fixed.
