### Changed
- `docs/SETTINGS.md`: the `accept_scope` row now says which changes run every landed acceptance command under
  `affected` (build and configuration files, test data, a file no task owns, non-code files, a language the map does not
  follow, a delete or rename, or a map that cannot tell) and what counts as documentation (Markdown, reStructuredText,
  text and image files, `LICENSE`, `CHANGELOG`, outside `src`, `test`, `tests` and `resources`). `tests/test_settings_doc.py`
  holds the kinds and folders to `mergejob.DOCUMENTATION` and `mergejob.NOT_DOCUMENTATION`.
