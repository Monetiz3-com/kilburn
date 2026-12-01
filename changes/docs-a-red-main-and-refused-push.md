### Changed
- `docs/HOW-IT-WORKS.md` and the Master PRD: a red main opens one urgent card for a run of failures, named for the first
  version that failed, so the repair's own landing opens no second card; a push to `prod` that git refuses is shown on
  the page with git's reason, nothing is released, and the next pass tries again.
