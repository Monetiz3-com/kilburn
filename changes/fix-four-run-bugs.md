### Fixed
- A task's failure count resets when a run moves it forward or it enters a new stage, so `max_failures` counts
  failures in a row; before, failures added up over the task's life and later stages went to a person.
- Every remote-tracking ref is named in full (`refs/remotes/origin/<branch>`): a tag or branch called `origin/main`
  can no longer stand in for main in the runner, merge job, gates, evidence, health or mirror.
- The pre-tool hook answers an allowed call with Claude Code's explicit allow decision. `claude -p` asks no one, so
  with a bare exit 0 every edit and command was refused and a builder could change nothing.
- A grade is bound to its PR and its full main SHA: a pass reads `passed on main <40-hex sha> for #<n>` and a failure
  `#<n> main <40-hex sha>: ...`. The job parses that identity and compares it whole (never as a prefix, so #1 is not
  #10), so a failure holds only for the same PR on the same main, a new main grades the head again, and a pass for one
  PR is never another's.
