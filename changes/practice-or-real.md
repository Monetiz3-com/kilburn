### Added
- A project is `mode: practice` or `mode: real`, and set-up asks which in one plain question. In real work every
  agent runs in the sandbox: the runner starts no agent without it and says why in three plain sentences, `doctor`
  refuses, and set-up checks that the sandbox works before it finishes. A model tool the kit cannot wrap
  (`models.<side>.wrapped: false`) is refused in real work until its own sandbox is on and confirmed with
  `models.<side>.own_sandbox_confirmed`.
- In a practice project the page carries a standing line, and `doctor` says exactly what the guard stops and what it does
  not: a program an agent writes, or a command built up from pieces, can read the owner's sign-in and approvals.

### Changed
- Set-up always writes the mode; the older answer `practice` to the question about where the checks run still works.

### Tests
- `tests/test_attacks_mode.py` holds the rule through set-up, `doctor`, the runner and the page, and documents three
  ways round the guard (an interpreter one-liner with a joined path, a command named through a variable, a script
  written and then run) as known limits of practice mode, not as things the guard stops.
