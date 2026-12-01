### Fixed
- A new acceptance test must fail by running: a syntax, import or collection error, no tests collected, or an error
  before any assertion no longer counts as a failing test. `acceptance_fail_codes` and `acceptance_norun_patterns`
  say what "ran and failed" and "did not run" look like, and are read from main like the other rule keys.
- A test must also show it ran: `acceptance_ran_patterns` (unittest and pytest summaries by default; `[]` switches the
  check off for runners such as `sh`) must match a line of output, so a crash or silent exit at module level is refused.
  The "did not run" patterns now match only the runner's own lines, not assertion text.
- The hello example's acceptance test now checks that `src/greet.py` exists before importing it, so it fails by an
  assertion and not by an import error.
