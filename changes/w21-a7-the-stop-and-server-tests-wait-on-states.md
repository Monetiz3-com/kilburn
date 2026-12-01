### Fixed
- The tests that start a child process and then read what it wrote, or look for it to be gone, waited a fixed number of
  seconds (or read at once), so on a loaded computer they could read a file that was not there yet. They now wait for
  the state the child writes, and fail in words if the process that was to write it ended without. This covers the
  stop tests (the container's name), the adapter tests, the server tests and the runner's interrupt test.
- A stop ends the project commands in flight (git, a test run) as well as the agents, and its line "stopped N agents"
  counts only the agents.
