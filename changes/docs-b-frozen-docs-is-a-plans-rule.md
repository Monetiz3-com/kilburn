### Changed
- `docs/SETTINGS.md`: the `frozen_docs` row says what the code does: a plan may not change a frozen document, and a task's
  own change is not checked against the list (only the plan code reads it; `tests/test_settings_doc.py` trips if the
  grade of a task starts to).
