### Fixed
- The machine costs nothing when there is nothing to do. A status is posted only when it differs from what the machine
  already holds on that commit (the one `Writer.status`), so a change that waits for the owner is not written again every
  pass and is not activity: the loop exits idle instead of staying awake.
- The cloud template starts the loop, switches the machine off when the loop exits, limits one run (`MaxRunMinutes`) and
  creates a spend alert with an amount the owner gives (`MonthlySpendLimit`, `AlertEmail`). The template test refuses a
  template with no switch-off, no run-time limit or no spend alert.
