### Fixed
- A wave report whose cards have no recorded run now says so in its own figure (`this_wave`: 0 runs) instead of
  leaving it out and showing only the project's total. The line `tasks: ...` counts every state the report has, in a
  fixed order with any new state after the known ones, so a state added later cannot drop out of the count; a task not
  opened is counted as `unopened`.
