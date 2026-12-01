### Added
- Staging and production (`scripts/sfk/release.py`). After a landing the machine runs `staging_cmd` then `verify_cmd`
  for that exact main version in a clean checkout, with only the staging services' secrets, and records `verified` or
  `failed` as a status on that version. A failed staging pauses further landings (each open change is told "not run:
  staging failed ...") and shows first on the page, until a later version verifies. A version is released at most once.
- Production moves only on the owner's `promote` record for a version verified in staging: the `prod` branch moves
  forward only (never forced), then `production_cmd` and `verify_cmd` run with only the production secrets. If verify
  fails the machine rolls back by itself (`rollback_cmd`, then the branch) only when the release is recent
  (`rollback_minutes`) and no task in the range is marked `data_change`; otherwise it stops and the page offers the
  owner `drop` (roll back now) or `hold`. A rolled-back version needs a new record. The page lists the promote item and
  names the last release; task manifests accept `data_change`.
- Settings read from main: `staging_cmd`, `verify_cmd`, `production_cmd`, `rollback_cmd`, `rollback_minutes`,
  `release_timeout_minutes`, `services`, `secret_cmd`, `secret_cmd_env`, `approval_store`.
