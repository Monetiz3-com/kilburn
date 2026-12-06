### Fixed
- The checks workflow names each job once again: bringing the macOS choice over from the public copy had written the
  lint, self-check and fragments jobs twice, which GitHub refuses as a whole file. A test now refuses a workflow that
  names a job twice.
