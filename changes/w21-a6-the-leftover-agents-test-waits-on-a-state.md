### Fixed
- The test of the next runner ending an agent a dead one left waited a fixed number of seconds for the doomed runner
  to start its agent, which a loaded computer could miss. It now waits for what the runner did, and puts the real tick
  back with `mock.patch`.
