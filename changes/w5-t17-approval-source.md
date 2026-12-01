### Added
- `approval_source` is wired into the merge job. With `records`, an owner's approval comes only from the approval
  records, read by the one reader (`approvals.read`): a record for exactly this version of the card, by an owner on main,
  with no conflicting decision. An approving GitHub review by an owner login does not count, a record for an older
  version does not land the newer one, and a record the merge job has acted on is marked applied, so it acts once.
  `approval_source`, `approval_sync` and `approval_applied` are rules read from main. With `review` (the default)
  nothing changes.
- `approval_source: records` with no `approval_store` is refused when the config loads, and the merge job never falls
  back to GitHub reviews. An item is named `<kind>/<id>` by one function, `approvals.item` (`card/<task id>`,
  `plan/<pull request number>`, `lessons/<pull request number>`, `release/<version>/<count>`), which the page, the
  merge job and the release all call.
