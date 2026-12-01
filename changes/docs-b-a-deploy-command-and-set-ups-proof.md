### Changed
- `docs/SETTINGS.md`, the section on commands the kit runs: a deploy command (`staging_cmd`, `verify_cmd`, `production_cmd`,
  `rollback_cmd`, `running_cmd`) is not a test of a change: it runs in a clean checkout of the exact main version, with the
  allowed environment names, `FACTORY_RELEASE_SHA`, `FACTORY_RELEASE_ENV` and its environment's release secrets only, with no
  set-up command, container wrapper or test servers, under `release_timeout_minutes`, and a retry runs exactly like the first.
  Set-up proves the test command on the owner's own computer as the grade runs a command (same `gate_env`, set-up
  commands, servers and time limit) but with no container wrapper and not the grade's own home folder.
  `tests/test_settings_doc.py` runs a release command in a real checkout and reads the proof's code.
