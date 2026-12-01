### Added
- `factory hidden sync` copies the planning side's hidden checks (`hidden_source_dir`) to the checks machine
  (`hidden_checks_dir`) with the command in `hidden_sync_cmd`, and refuses, copying nothing, a check whose text is in
  the repository or a folder inside it. Messages name a check and a file, never its content.
- Once per wave, with main green, the machine plants one known fault (a fixed list of simple ones) on a scratch copy of
  main and runs the open and hidden checks on it. A wave whose checks all pass on the fault is reported on the page as
  "the gate did not catch a planted fault". The result is kept on the machine in `.factory/planted.json`.
- The plan skill now has the planning side write the wave's hidden checks.
- Hidden checks that did not run (a missing folder, a check that could not start) catch nothing: the page says "the
  hidden checks did not run" with the reason, and a wave where no fault fits a product file says so. A copy of a check
  with one word changed is not found by the sync check; it stops a check being pasted, no more.
- The proof first runs the gate on a copy of main as it is; if that already fails, the proof did not run and the page
  says so, so a failure is always the planted fault's doing. The fault goes into a second, fresh copy.
- Nothing is tried or said before a task has landed: a wave is proven on the first pass after something has landed.
