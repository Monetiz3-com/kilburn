### Added
- `factory change impact` lists, for each requirement of the plan that changed or was retired against main, the wave
  tasks that serve it and, for each open card, its spec folder, its acceptance tests and its approvals.
- A card remembers the requirements it serves, as a hash of each line in the Master PRD on main. When a line it serves
  changes, is retired or goes, the card goes back to the spec step: the writer (or, once the spec has landed, the
  planning side's re-cut) runs again, approvals on the version built under the old line are dismissed, and the note
  names the requirement. Cards that serve only untouched requirements keep their evidence and approvals.
- A landed task is never reopened: `plan check` refuses a changed requirement that a landed task served and no task
  that is not landed names. A task records its wave task in `wave_task` in its manifest so this is read from main alone.
- A new task may retire a landed acceptance case by naming its path under `retires` and deleting it; the grade refuses
  an edit to a landed case, and a landed task's `accept` that runs a retired case is no longer asked.
- `factory plan open` refuses to open a second change of requirements while another plan pull request is open, and
  says which.
- Each `retires` entry is checked where it lands (spec and re-cut): it must be an acceptance test that is on main at
  that moment ("retires X, which is not a landed acceptance test"). A landed task's `accept` is skipped only when it
  runs nothing but retired cases (`sh <retired path>`); any other command still runs and fails if it needs the case it
  names. A spec, not only a re-cut, may retire a landed case of any task by naming it: only the review and the owner
  stand between a spec writer and another task's check, so read a `retires` line in a spec as a decision.
- A `retires` entry must also belong to the task that names it or to its `parent` (the task it changes): a case of any
  other task is refused ("belongs to another task").
