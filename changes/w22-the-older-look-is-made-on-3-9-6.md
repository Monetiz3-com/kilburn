### Changed
- `tests/push.py` makes its older look on Python 3.9.6, the oldest patch level a Mac ships (`uv python find 3.9.6`
  first, then any `python3.9`), and its first line says which interpreters it judged on, so a run on 3.9.25 is never
  taken for one on 3.9.6. Where neither is there it says `uv python install 3.9.6`. A landing also runs
  `tests/full.py --python "$(uv python find 3.9.6)"`, leak pass included, once.
- The tests that make a virtual environment for the judge make it from the interpreter the judge finds, not the one the
  tests run in, which under uv's 3.9.6 has no pytest.
