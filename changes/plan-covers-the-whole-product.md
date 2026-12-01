### Added
- `plan check` refuses a requirement that is not retired, is served by no task in any wave file and is not on the
  PRD's `## Later` list with a reason, naming the requirement and its line. A later line with no reason, or naming a
  requirement that does not exist, is refused too.
- The first wave of a new project (`project: new`) holds one task.
- Each task says what it must not change (`must_not`), how it is undone (`undo`) and its size in changed lines
  (`size`); a task above `task_lines_max` (400) is refused.
- The plan templates gain the sections the check requires filled: Architecture, Outside services and Later; the check
  also refuses a README that says nothing about the product (the owner section set-up writes does not count).
- The page's progress is the requirements served by landed tasks over the requirements that are not retired
  ("1/3 requirements served by landed tasks"); with no requirement lines it counts cards as before.
- The first wave of a new project is the first wave file in the order the queue reads them (`queue.wave_order`: by the
  number in the file name), and every wave file names its number as a whole number or is refused.
- A requirement counts as served only when every task that serves it has landed; the page says how many are partly
  served.
