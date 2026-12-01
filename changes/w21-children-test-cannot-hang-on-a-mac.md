### Fixed
- The test that holds that a project's commands end with their caller no longer hangs where there is no `/proc` (a Mac):
  it waited for a process to become a zombie by reading `/proc`, which a Mac has not, and waited for ever. It asks `ps`
  there, every wait in the file ends in a failure after a limit, and the case that reads what a zombie is to `alive` from
  `/proc` is skipped where there is none. Two cases run the caller with no `/proc` to read, as a Mac is, and hold that
  the command and what it started still end by signals and process groups alone.
