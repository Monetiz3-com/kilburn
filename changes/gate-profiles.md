### Added
- Gate profiles (`gate_profile` on main): `python-unittest` (the default, unchanged), `python-pytest`, `ts-vitest` and
  `ts-jest`. A profile fills the acceptance tests' file pattern, command, the lines that mean "did not run" and "ran and
  failed"; what the config sets by hand wins. A vitest file that fails to load, or a jest suite that fails to run, is
  refused as not run, and a TypeScript or JavaScript acceptance test that imports, requires or reads code under its
  task's paths is refused with its line.
- The gate's time limit comes from what adoption measured: `factory adopt` times the gate twice and reports
  `gate_measured_seconds`; the limit is twice that, and never below `test_timeout_minutes`.
- `gate_services_start` and `gate_services_stop` start and stop the services the tests need on the machine around the
  grade. A service that does not start is "not run" (a pending status, no comment, no attempt): no change is blamed.
- The service commands run from a clean checkout of main, in a clean environment, never from the change under grade, so
  a start script a change edits is not run. Services that fail to start for longer than
  `gate_services_deadline_minutes` (60) become the page's first item, "the test services do not start: <first line>".
