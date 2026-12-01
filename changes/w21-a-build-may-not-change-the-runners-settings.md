### Fixed
- A build can no longer land with its acceptance test never run by planting a pytest setting: with real python3 and
  real pytest, a build whose task paths include the whole tree (`**`) could add a `pytest.ini`, `setup.cfg`, `tox.ini`
  or `pyproject.toml` that names a plugin of its own (`addopts = -p ...`, `pythonpath = ...`), print `1 passed` and end
  the process, and the merge job read that as a pass. The merge job now refuses a build that adds or changes a
  `pytest.ini`, a `sitecustomize.py` or a `usercustomize.py` where the runner loads it, or the lines that set the runner
  in a `tox.ini`, `setup.cfg` or `pyproject.toml` (a change to the dependencies in the same file still lands).
- `tests/test_w21_real_runners.py` runs the real python3 and the real pytest (where installed) under the shipped
  python profiles, through the real grade: every way of faking a pass (the process ended at import, a printed pass, an
  exit code rewritten at exit, a conftest or a sitecustomize or a package file the build adds, a test the build
  replaces, a plugin named in a config file) must be refused, and each plant is shown to fake a pass out of a bare runner.
