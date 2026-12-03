### Fixed
- A test of an exception in the kit's caller sends its signal to the main thread, not to the process: the
  signal could land on the helper thread that sent it, and the main thread, waiting for the command, ran no handler
  until the command ended, so the test hung now and then (seen once on GitHub's runner, under the 256-file limit).
