### Changed
- `CONTRIBUTING.md` names `python3 tests/full.py` as the full set a landing runs, and says what its two parts do (every
  test in a process per file, then the leak pass in one process in both orders); `docs/REAL-RUN.md` item 32 runs it.
- It says the leak pass splits each order into two halves when one order would take more than ten minutes.
