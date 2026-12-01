### Added
- The code reader reads Python with the standard library's own parser: public names with their lines (and what
  `__all__` passes on), every import, resolved by the project's own layout (relative and absolute, `src` layouts,
  namespace folders). A file the running Python's parser cannot read (broken syntax, an expression nested too deep) is
  read by simple rules instead and says so. Areas gain the area-to-area import graph with its cycles, the tests of an
  area (by import, and by name: `test_x.py`, `x_test.go`, `x.spec.ts`) and the files no test was found for, and the
  map says what share of the project's own imports it could follow. `factory map reach PATH...` lists who imports
  those files (one hop through a file that only re-exports, counts exact, the list cut at 20), the tests that cover
  them, and says when it cannot tell; it states that reach lowers risk and proves nothing.
