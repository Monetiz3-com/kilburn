### Added
- `doctor` reports an agent account (builder or reviewer) that is an administrator of the repository, in three plain
  sentences; write access is all an agent needs.
- `doctor` refuses when the folder is a copy of a different repository than the one the settings name.
- `doctor` says whether the repository is public or private and what GitHub's hosted checks cost in each case.
- A test fails when the kit's core grows past the size `CONTRIBUTING.md` states, when a setting in the defaults is read
  by no code, and when code reads a setting that has no default.

### Changed
- The default number of builders is two.
- The queue passes the project kind to the plan check, so the first-wave rule of a new project holds there too.
- With two builders, the one maintenance card of a wave still holds: the later card yields to an earlier one that has
  not started yet, so both cannot start in the same pass.
- Eleven settings the code already read now have defaults (empty or off), and the dead `health_label` is gone.
- The stated size of the core is about 19,000 lines.
- The learn module no longer says the merge job does not call the lessons check, and the flow table no longer says the
  change command is not built; the test that proves it is named there.

### Tests
- `tests/test_attacks_small.py` holds H13's checks. In `tests/test_setup.py` the doctor test now runs on a practice
  project in a copy of the repository its settings name.
