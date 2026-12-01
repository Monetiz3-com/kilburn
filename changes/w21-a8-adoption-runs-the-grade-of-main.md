### Fixed
- Adoption's two timed runs of the gate on main are the grade of main itself (`mergejob.graded_tree` and `mergejob.grade`,
  as the full run of main does): the set-up command, the fast check, every gate with its own set-up and servers, the
  `gate_env` names, the container wrapper and the grade's home folder. They ran only `test_cmd` before, so a project
  whose gates needed their own set-up or server was told its gate fails on main as it is, or passed here and failed in
  the first grade. `must_keep_cmd` runs in the same tree, with the same servers, environment and wrapper.
- A `test_cmd` written as a list no longer stops a grade at the line that logs the command; the log shows the one line it
  runs as.
- A grade that fails for any reason, even after every command exited 0, is a failing gate run in adoption, and the reason
  is the last line the owner reads. Adoption grades the commands only: the checks of landed cards are not part of it.
