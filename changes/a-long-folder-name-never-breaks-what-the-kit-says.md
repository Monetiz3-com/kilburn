### Fixed
- `fresh uninstall` no longer stops with an error when the undo of a single file is a long command, as it is when the
  project sits in a folder with a long name (a Mac's temporary folder is one); the single file's whole command is
  said. And when a judging command did not run, the reason the runner gave (`No module named pytest`) stays in what
  the kit says even behind a long folder name, instead of being cut off.
