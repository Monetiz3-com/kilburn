### Added
- `factory machine --once`: one pass of the checks machine. It fetches, tests main alone once per main version (the
  result is a `factory/main` status on that commit) and, if main is red, tells each open change "not run: main red"
  instead of failing it. Otherwise it grades each open change on its exact head in a clean checkout (the existing
  merge-job grading, which still needs its container wrapper), lands what is approved, refreshes the status page and
  exits. Each open change ends the pass with `passed`, `failed` or `not run: <reason>`. A second pass with nothing new
  writes nothing.

### Changed
- The runner and machine lock files record the process, the boot and the process start time, so a lock left by a
  crash or by a machine that rebooted no longer blocks the next run.
