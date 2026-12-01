### Fixed
- `plan check`, `plan open` and the grading searched the code once for each phrase of each requirement the trace calls new,
  and a `git grep` that printed no line ran to its end (about fourteen seconds on a large main) because the time limit was
  looked at only when git printed one: the check took a quarter of an hour on a plan with many such requirements. A timer
  now ends git itself at the limit of one search (twenty seconds), and says the search was cut short. The whole check has one
  deadline of a minute; past it no more requirements are searched and a last note says how many were searched of how many,
  and that the others prove nothing either way.
