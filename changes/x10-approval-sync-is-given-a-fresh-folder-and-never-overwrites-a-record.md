### Fixed
- An approval that came in from the cloud store could fail to land. The owner's `approval_sync` command used to copy
  into the store itself, and the records there are read-only on purpose, so a plain copy worked the first time and failed
  with "Permission denied" the next time a pass called it (a pass calls it for the decisions, for each card and for the
  release), for every account but root: the approved change was reported "not run". Machines that ran the tests as root
  never saw it. The command is now given a fresh empty folder for each call; the kit takes in only whole records the
  store does not hold, as read-only files. A file under the name of a held record is skipped when identical and refused,
  with a line, when it differs; a file that is not a whole record or is a link is left out, and nothing from the cloud ever
  replaces a stored record. A command of the old form (the cloud folder, then `{store}`) keeps working. Every check a
  reader makes on a record is the same as before.
