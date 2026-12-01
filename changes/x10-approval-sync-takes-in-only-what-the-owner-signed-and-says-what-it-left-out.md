### Fixed
- A pile of files in the cloud folder can no longer slow every pass: with `approval_public_key` set, a record whose
  signature does not verify is never taken in; at most 200 new records are taken in by one sync (the rest wait for the
  next pass); a file over the size of a record (4,096 bytes, the reader's own limit) is left out. The page says, in one
  sentence, when records were left out or wait.
- The documented `approval_sync` example no longer fails on the first day: it exits well when the cloud folder is still
  empty, and the page shows the setting's own value beside the script. A text value of the setting runs through the shell
  as a command, as the other command settings do, instead of one letter at a time.
- A copy of a held record spelled differently (pretty-printed) is silent, and a file system with no hard links says so in
  one sentence (for the sync and for a record written locally). The kit's own leftovers of a killed sync (its temporary
  folder, a half-written record) older than a day are cleared at the next sync.
