`tests/fast.py` now also closes with the change-note check (`fragments check` against origin/main when that exists: a
note that already landed may not be edited) and the lint (`ruff check` and `ruff format --check` over the code and the
tests; when ruff is not installed it says "lint not run: ruff is not installed"), each on its own line, and fails if
either refuses. A test plants an edit of a landed note and sees the check refuse. The first run of it found such an
edit: the README note appended to a landed note, now a note of its own.
