- The kit maintainers' own tools move out of the core into a package beside it: `scripts/kitkeeping/` holds
  `fragments.py`, `flowtable.py` and `publishcheck.py` (nothing else changed), with its own ceiling of 700 lines and its
  own lines in CONTRIBUTING and in MODULES. The core stands at 20,853 lines, 613 fewer.
