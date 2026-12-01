### Fixed
- A command the kit starts for a project (the test run, a grade, a release step, set-up's proof of the gate) now ends
  with whatever started it. It is the leader of a process group of its own, and the whole group is ended when the
  caller is stopped (Ctrl-C, the terminate or the hang-up signal, where the stop is caught), when the caller fails, and
  when the command's time limit runs out. Before, only the shell that ran the command was ended, and the project's own
  test process kept running with no parent, inside a folder the kit had already deleted. A process the kit did not
  start is never touched. A process a command leaves behind after it has returned still ends with it only once the
  command's output is closed; one that holds the output open is ended at the time limit.
- A process that has ended and only waits to be collected is no longer counted as still there. Where nothing collects
  the orphans of a killed command (the first process of a container), it used to stay "there" for good, and a command
  whose group held one would have waited for it without end.
