### Added
- `factory machine --loop`: passes of the checks machine, `machine_interval_seconds` apart (60), until the machine has
  been quiet for `machine_idle_minutes` (15): then it prints "machine: idle ..." and exits, so whatever started it can
  switch it off. A pass is quiet when it posted no status or comment, landed nothing, opened no card and ran no release
  step. Passes never overlap (the machine lock), and all state is on GitHub, so a pass cut off after grading and before
  landing lands on the next start and grades nothing twice.
