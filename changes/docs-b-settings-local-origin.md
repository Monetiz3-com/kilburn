### Changed
- `docs/SETTINGS.md`: a row for `local_origin` (false by default; the folder-origin trial and the demo): a push goes to the
  address recorded at the first push and is refused when origin differs, or to `https://github.com/<repo>.git` when it is
  off and `repo` is set; set-up turns it on for a folder origin; `doctor` says one line when it is on beside a GitHub
  origin. It is read from the project's own settings file, not from main (it is not one of the merge job's rule keys).
  `tests/test_settings_doc.py` runs the refusal and the doctor line.
