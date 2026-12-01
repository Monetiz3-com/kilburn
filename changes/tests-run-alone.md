### Fixed
- Every test file runs on its own: `tests/_paths.py` is the one place that puts `scripts/` on the import path, and the
  files that imported `factory` before anything did (`test_mergejob`, `test_leaks`, `test_train`) now import it first.
  `tests/test_imports_alone.py` imports every `tests/test_*.py` in a fresh process, so an import that works only when
  another test file was loaded first fails by name.
