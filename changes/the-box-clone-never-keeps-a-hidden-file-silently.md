Under load, `git read-tree -mu` left some of the files the owner hid in a container's clone, printed "not uptodate; will
not remove from working tree" and exited 0, so the box held the old instruction files with no sign that it did.

### Fixed
- Leaving the hidden files out of a box's clone refreshes the clone's index, reads the tree out, and if any hidden file is
  still there reads it out again with `--reset`; if one still remains the container is not started.
