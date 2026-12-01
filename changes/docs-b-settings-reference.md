### Changed
- `docs/SETTINGS.md` rewritten: every setting of `DEFAULTS`, grouped by purpose (accounts, models, checks, approval and
  risk, release, adoption, limits, page, guard), with its meaning, kind, default, allowed values, the steps that read it,
  whether the merge job takes it from main, and what goes wrong if it is wrong; the keys inside each object setting;
  the environment variables the kit reads.

### Added
- `tests/test_settings_doc.py`: holds the page to `common.DEFAULTS`, the kinds and choices, `mergejob.RULE_KEYS`, the
  steps (each named step has a file that names the setting), every sub-key and every environment variable.
