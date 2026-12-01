### Changed
- Done means working in staging. Where a staging command is set, the page counts a task done only when a version that
  staging verified holds it; until then it is "landed, not yet shown working". The queue opens nothing new while more than
  `landed_unshown_max` tasks are in that state.
- A wave file may carry `limits` (`new_files`, `new_packages`: the most one change of the wave may add) and a `measure`
  (`name`, `command`, `target`). Once something has landed, the plan check requires both of every wave after the first. The
  gate refuses a change that adds more new files or new outside packages (`requirements*.txt`, `package.json`) than its
  wave allows (the wave is read from the card the queue opened; the limits from the wave file on main). The wave report shows
  the measure before the wave's first landing and now.
- The limits rule starts when a build has landed (not a plan or a spec), and the walk shows staging verifying the landed
  version before the page shows it done.
