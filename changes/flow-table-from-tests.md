### Added
- `factory flow-table`: the flow's steps, each with the tests that prove it (`docs/flow-proof.json`). The "Built today"
  column of the Master PRD's step table is filled by the script from those tests, never typed: a step with no test
  reads "Not built", one with a stated gap reads "Partly", else "Built: N tests". `--write` brings the PRD column and
  `docs/FLOW.md` up to date, `--check` fails when either disagrees with the tests (a named test that does not exist,
  or a cell that was edited by hand). A test runs the check on this repository and on a deliberate mismatch.
- `docs/FLOW.md`: the steps in their agreed numbers, each linked to the tests that prove it.
