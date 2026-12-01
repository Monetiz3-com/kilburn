### Fixed
- Looking for what is left of a process group no longer calls a group ended when the look at the computer's process
  list found none of its members: a member made after the list was taken was missed, the stop went on without ending
  it, and a project command could wait for it to the end of its own long sleep (once in forty runs beside a full test
  run). Only a group whose members were all seen ended and waiting to be collected counts as ended.
