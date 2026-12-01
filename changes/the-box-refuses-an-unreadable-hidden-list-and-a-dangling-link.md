A box whose list of hidden files cannot be read is not started, and a dangling link of a hidden name is not counted as
gone.

### Fixed
- When the list of files the owner hid cannot be read, the container is not started, with a plain sentence; before, the
  box's clone kept every old file.
- A link whose target is missing, under a hidden name, is found in the clone and reported, not taken for removed.
