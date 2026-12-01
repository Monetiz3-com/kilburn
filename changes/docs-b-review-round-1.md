### Changed
- `docs/SETTINGS.md`: about forty rows corrected after review (who refuses a wrong setting, `merge_mode`, `owner_approval`,
  `rollback_cmd`, `staging_cmd`, `hold_deadline_hours`, `agent_budget`, `relay` and the API keys, and others), the
  environment variables listed in full, the model defaults printed, each risk kind described.
- `docs/FORMATS.md`: the rule table, the labels, the marks (`Part of #`, `factory-refused`, `FACTORY TRUST`, `RECUT`),
  the statuses and the record signature corrected after review.
- `docs/SKILLS.md`: what `all` means, the side of the skills only the planning tool reads, and the known wrong step of
  `plan-check` are stated; `docs/COMMANDS.md` and `docs/ARCHITECTURE.md` follow the naming (the runner, the checks
  machine, the landing account) and the API-key rule.
- Tests: every message the settings page quotes must be in the code; each mark in the formats page is in the module that
  writes it; the skills page holds the `plan-check` step error until it is corrected.
