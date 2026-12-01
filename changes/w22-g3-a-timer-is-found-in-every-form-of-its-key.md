### Fixed
- A workflow on main that runs on a timer is found whatever form its YAML gives the key: a block, `on: {schedule: [...]}`,
  a quoted `"schedule":`, `on: [push, schedule]`, a list of triggers. The rule is the word `schedule`, not a list of
  spellings, so the cut-over's steps 1 and 2 are held by every one of them and the administrator's list names it. A file
  that only says the word in a comment or a string is held too (the safe side) and is cleared by `timers_checked` as before.
- The reader that doctor and set-up use to list a project's timers reads the same word, and a timer whose cron it
  cannot read is listed as "a schedule in a form not read here" and not dropped. Where the project's timers are its own,
  doctor now says that the factory runs as it is and that its cut-over waits until each is removed or listed in
  `timers_checked`, not only that there is nothing to do.
- The cut-over's line on the page now says what holds the step it is at, by name: a timed workflow on main or the
  changes that still carry the old queue's label, not only who is to do the step.
- Known limit: a double-quoted key written with an escape (`"sch\x65dule":`) is a schedule key to a YAML parser and is
  not found by the word rule; reaching it takes a deliberate hand on `.github/workflows`, which the scope rules keep
  from agents.
- The runner starts no agent while the rules on main are ones the machine refuses (a value of the wrong type), and says
  why in the line it prints; the page already said the factory was stopped. Settings on main that are JSON but
  not an object get the same advice as garbled ones, not "run set-up again".
- `cutover --back` while step 7's settings change is still open now says so on the page, by number, and says to close it
  a later merge would make the factory the lander again.
