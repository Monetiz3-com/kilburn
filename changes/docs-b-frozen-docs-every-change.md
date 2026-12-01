### Changed
- `docs/SETTINGS.md`: the `frozen_docs` row now follows the code: a plan is refused at `plan check` and `plan open`, a spec
  or a build that touches a frozen document is refused by the merge job as out of scope, and the list is read from main
  only, so a change cannot unfreeze its own document. `tests/test_settings_doc.py` holds that the merge job reads the list
  from main (`mergejob.RULE_KEYS`).
