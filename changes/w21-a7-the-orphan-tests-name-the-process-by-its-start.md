### Fixed
- The tests of the orphan fix looked for "the sleeper" by its process number alone, and a busy computer can give a
  number to another process; one of them failed once in a loaded run. They now know the process by its number and its
  start time, wait until it is not running (a process that has ended and waits to be collected is not), and fail in
  words only after a long ceiling that is there so that a process that never ends cannot hang the run.
- A stop signal that came in the main thread right after a project command's process was made, and before it was
  registered for the stop, left that command running with nothing to end it (about one run in twelve under heavy
  load). The signal now waits until the process is registered and then goes on.
- The next runner ends the groups a dead one left through the same function that ends an agent of its own
  (`adapters.stop_proc`), and no longer also compares an entry's time with the computer's last start: the start time of
  the leader, which an entry now must match, already tells a process of an earlier start of the computer apart.
