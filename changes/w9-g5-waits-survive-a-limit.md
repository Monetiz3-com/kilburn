### Changed
- A wait never counts as an attempt: only its deadline ends it. The rule "three waits in a row count as one attempt"
  is removed.
- A wait for a usage limit or a sign-in (`side_waits` in config) holds the whole model side: the runner starts nothing
  there and every card on that side says the same reason.
- A run cut short because the computer slept (the clock jumped by more than `agent_timeout_minutes`) is a wait.
- Lost connections join `wait_patterns`.
- A step that raises an error three times in a row on one card puts it in a named wait with a deadline and the error's
  first line; past the deadline it parks with `retry` and `drop`.
- A lost connection may repeat at most `network_wait_max` (three) times in a row on one card (`network_waits`); the
  next one counts as one attempt and says so. A task about network code can print the same words as a lost
  connection, so lower `wait_deadline_minutes` if such tasks should reach a person sooner.
- The page shows a side-wide hold on every card of that side. The holds and the step-error counts are kept in
  `.factory` on the machine that runs the runner: a second runner on another machine does not see them.
- A park from repeated step errors that could not be written to GitHub is kept and tried again.
