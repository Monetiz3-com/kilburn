### Added
- `lander` on main: `old` or `factory` (default `factory`). While it is `old`, the machine never merges: an approved
  factory change is handed to the old queue with the label that queue reads (`old_queue_label`), once, and `factory
  protect` refuses to run. A change the factory did not create already gets nothing from the machine.
- `factory cutover [--step N]`: the hand-over as a checklist, each step checked from GitHub and recorded in
  `.factory/cutover.json` before the next: the old queue is frozen (no change carries its label), its last run has
  finished (`old_queue_workflow`), the old agents have no open changes (`old_agent_accounts`), the cut-over version is
  written down, the approver rule is moved to records, the old checks (`old_checks`) are off in the branch protection,
  and `lander` is `factory`. It prints the way back first and refuses a step while an earlier one is not true.
  Stopping the old process's own machinery stays a person's job: the checklist says what, and checks that it is off.
- The cut-over's record, with the version written down, is a comment on the page issue (the factory's own logins), so a
  second computer sees the same checklist. Steps 5 and 7 judge the settings as they are on main, as the machine reads
  them. Once step 1 is recorded the machine holds an approved change ("the cut-over is in progress") and hands nothing
  to the old queue until the last step is done.
