### Fixed
- `factory machine --once` always prints every change's result: a page that cannot be written (no `page_issue` on
  main, say) is a final line "page not written: <reason>", never an exception after a landing.
- Results are labelled truthfully: a merge that landed and then halted is `passed: landed, then halted`, a merge
  GitHub refused is `not run: merge refused by GitHub: <reason>`, and a change whose approval went away is
  `passed: waiting for approvals`.
- A red main is tested once more on a later pass. If it passes, main counts as green and the page says "main is
  unstable: failed once, passed once at <version>"; if it fails again it stays red until main moves. A version of
  main is never tested a third time.

### Added
- `checks_on` (a rule read from main): `runner` (default, as before) or `machine`. With `machine` the runner's tick
  runs no gate and posts no `factory/scan` or `factory/test`; the checks machine scans each change and posts the
  tests from the grade it just made, on the exact head under its own identity, and a gate status from any other
  account never counts.
