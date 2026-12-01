### Added
- `factory plan check`: refuses a plan that is not finished. It reads `docs/plan/requirement.md`, the Master PRD
  (one line per requirement, each with a stable id `R-<n>`) and each `docs/plan/wave-<n>.json`, and names the file and
  line of every problem: an open question or an unfinished marker, a requirement id used twice or one that was on main
  and is gone, a task that names no requirement or an unknown one, a requirement of the wave that no task serves, a
  task with no goal or with no or more than seven acceptance lines, and a wave larger than `wave_size` (default 5).
  Templates for the three files are under `templates/plan/` and fail the check until filled in.
