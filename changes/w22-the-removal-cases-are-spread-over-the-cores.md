### Changed
- The 66 whole-walk removal cases (a piece's code is taken away and the walk must stop at the step that needs it) were
  one test in one worker, four walks at a time, however many cores the computer had. They are now six modules of eleven
  rows (`tests/test_end_to_end_removals_1.py` to `_6.py`, every sixth row each), so the runner gives each its own
  worker, and a module runs its walks as many at a time as the cores allow when shared among the six (rounded up, at
  most 16 cores counted). Every row is still a whole walk and no limit was raised; a test holds that the six modules
  together hold exactly the rows of `REMOVALS`, none twice and none missing.
- What it costs: a walk's time is its count of git starts (measured: 19 to 22,129 a walk, about 7,900 on average,
  about 520,000 for the 66, at about 11 to 12 ms each on Linux). On a Mac an estimate, not a measurement: 30 to 55 ms a
  start would make each of the six modules take 15 to 26 minutes on 18 cores, against 90 to 125 minutes for the one
  test it was; the heaviest single walk is itself about 11 to 20 minutes there, which splitting cannot shorten.
