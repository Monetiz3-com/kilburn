### Changed
- `docs/SETTINGS.md`: the rows of the commands the kit runs for the project (`staging_cmd`, `verify_cmd`, `production_cmd`,
  `rollback_cmd`, `running_cmd`, `test_cmd`, `grade_setup_cmd`, `hidden_sync_cmd`, `summary_cmd`, `progress_cmd`,
  `secret_cmd`, `must_keep_cmd`) say that every local process the command starts ends when it returns, and a new section
  says so once, with where a process that must outlive the command belongs (a service manager, a container runtime or a
  pack's server recipe). `tests/test_settings_doc.py` starts a background process through the kit's run and through a plain
  run and holds the difference, and holds that each module that runs these commands uses the kit's run.
