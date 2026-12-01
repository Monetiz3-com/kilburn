### Added
- `factory queue` opens a card for each task of the approved wave files on main (`wave_dir`, default `docs/plan`, one
  JSON file per wave) whose dependencies have landed, in file order, up to `parallel` cards still open. A card carries
  a `Wave task: <wave>/<id>` line, so a task is never opened twice. A task whose dependency is parked or dropped is
  listed as waiting on it, with the reason. A wave file with an unknown dependency, a cycle, a repeated id or an
  unknown risk label is refused as a whole and nothing is opened. `factory machine --once` runs it after landing.
- Only cards written by the queue's own accounts (the runner's, the merge account's) count as opened: a `Wave task:`
  line pasted into an issue by anyone else is ignored. `wave_dir` is one default in the shared defaults, `docs/plan`.
