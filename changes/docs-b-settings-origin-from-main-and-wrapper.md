### Changed
- `docs/SETTINGS.md`: the `local_origin` row says a push reads `repo` and `local_origin` from the settings on main, never
  from the local file, and what a project with no settings on main yet is pushed to. The `FACTORY_GRADE_WRAPPER` entry
  says what `factory doctor` really does with a wrapper: it never says `ok`, notes that it read only the text, names
  the wide shapes as a PROBLEM and notes a container run with no user.
  `tests/test_settings_doc.py` runs a push against main's settings and the doctor lines for each shape.
