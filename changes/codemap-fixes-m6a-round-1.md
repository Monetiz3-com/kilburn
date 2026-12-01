### Changed
- The code reader keeps its history between builds even when a project has far more commits than files (the cache trim
  used to delete it, so every build re-read all of history), reads the commit log without being fooled by a file named
  like a commit line, and says in plain words when the count of files that change together was cut at its limit.
  `map reach` now reads a folder or a pattern as a task path does (`lib/`, `lib/**`, `lib/*.py`), and says it cannot tell
  for a pattern that matches no file.
