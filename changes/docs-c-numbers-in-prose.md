### Added
- `tests/test_doc_numbers.py`: every number in the prose of the README, `docs/*.md` and `docs/program/*.md` (not the
  wave files) that states a default, a limit, a count or a time is read from the code and compared exactly, or is on a
  short named list with its reason. Proved by twelve edits like the status auditor's (a rollback window, the plan
  limits, the size ceiling...), each of which now fails.

### Changed
- Sentences reworded so the number they state can be held: the PRD's set-up limits and cards at once, the lessons
  size in HOW-IT-WORKS; the code map design says the shipped `map_task_lines` default is 0, not the 8,000 it proposed.
- `docs/FAULTS.md`: real mode runs on the subscription sign-in by default, with its test; two code spans the wrapping
  had split are whole again.
