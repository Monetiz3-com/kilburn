### Added
- `owner_approval` (a rule read from main): `every` (the default) or `risk`. With `every`, nothing lands until an
  owner has approved the exact version: an identity in `owners` or in `approval_accounts` (the dashboard's own, later).
  An approval of an older version does not count; a clean merge of main keeps it, as it does for reviews. Specs are not
  asked. The runner waits for the owner at the merge step of every build.
- An agent account listed in `owners` or `approval_accounts` is refused with the reason, whatever the other settings.
- The status page lists what is cleared and waiting for the owner first, each with its version and whether it is plain
  or risky; plain ones are grouped so they can be approved together.

### Changed
- The shipped default is now `owner_approval: every`: a project that wants the risk table alone sets `risk`.

### Fixed
- A card the runner has already moved to `stage/human` stays in the owner's list with its version: the page reads the
  runner's recorded wait, not only this pass's decision. The refusal of an agent account as an owner says "the owner
  approves on the page, not with an agent's account", at set-up as well as when the config is loaded.
