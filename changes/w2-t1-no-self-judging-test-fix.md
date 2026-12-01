### Fixed
- The acceptance-test check that refuses a test importing the code it judges now also finds a package under a source
  folder (`from pkg.greet import x` with `src` on the path), and no longer mistakes a standard-library import for task
  code when the task's paths are a top-level pattern such as `*.py`.
- A test that runs or reads a file by its path (`src/greet.py`) is refused even before the build has written that file.
