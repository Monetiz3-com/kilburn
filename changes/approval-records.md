### Added
- Approval records (`scripts/sfk/approvals.py`): the owner's decision as one small JSON file (item, exact version,
  value, who, when, through what), kept in a store of write-once files named by the hash of their content. The reader
  refuses a record that is malformed, tampered with (name is not the hash), from someone not in `owners` or
  `approval_accounts` on main or from an agent account, for a version other than the item's current one, for an item
  that is not waiting, with a value the item does not offer, or already applied; each refusal is returned with its
  reason. The machine's own ledger of applied decisions keeps a repeated press from acting twice.
- Settings `approval_source` (`review` or `records`; with `records` a GitHub review by an owner does not count) and
  `approval_sync` (a command that copies new records in). The lander does not read them yet; that wiring comes after
  the owner-approval task.
