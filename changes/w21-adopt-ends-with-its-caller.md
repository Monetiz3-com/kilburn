### Fixed
- `factory adopt` ends with its caller, as `factory machine` does: a terminate or hangup signal while its gate runs ends
  the test servers and the project's commands it started and removes the work trees it made. Before, they stayed: a
  server kept running (and its port taken) until someone ended it, and two work trees stayed registered in git until
  the temporary folder was cleared.
