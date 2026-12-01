### Added
- Hidden acceptance checks. `hidden_checks_dir` (an absolute folder on the checks machine, outside the repository) and
  `hidden_check_cmd` (default `sh {path}`) are rules read from main. After the open checks pass, the grader runs
  every check in `<folder>/<task id>/` and fails the change with only each failed check's name and the one public line
  in `<check>.line`. A check's own output is never kept, so it cannot reach a log, status or comment. A configured
  folder that is missing or unreadable means "hidden checks not run" and the change cannot pass; a task with no
  folder grades as before. The container wrapper must be able to read the folder.
- The pre-tool hook refuses a command, read, search or write that names the hidden folder. The folder is read from
  the project's own config file and is in no agent prompt or environment.
- A guard cannot keep a folder hidden on the builders' own computer: hidden checks are only hidden when the checks
  run on the checks machine (`checks_on: machine`), and `factory doctor` warns when they are set with `checks_on:
  runner`. The hook compares resolved paths by prefix (a detour through `..`, a doubled slash, a link or a quoted
  split does not get through); a shell variable or a command substitution still can.
- A hidden-check folder whose name matches no task is reported by `factory machine --once` and on the page, not
  ignored.
