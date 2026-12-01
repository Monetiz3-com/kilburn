### Added
- `factory report --wave N`: from GitHub and main, for each task of the wave file: landed, dropped, parked, still live or
  carried into the next wave, the hours from card to landing, attempts, review rounds, every wait and its reason, the
  owner's decisions and whether main reverted it; and, from the run records, the number of agent runs and their minutes by
  role (agent runs now record their seconds). With no minutes recorded it says "not measured". No money figure is made up.
- A wave is closed when every task is landed, dropped or named in the `carried` list of the next wave file on main in the queue's own order (it
  arrives through a plan pull request). The report is computed each time and written nowhere; the page shows a line per wave.
- The page's held-change line reads "N changes held: the cut-over is at step k since <time>".
