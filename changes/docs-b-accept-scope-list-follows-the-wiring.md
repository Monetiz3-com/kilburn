### Changed
- `tests/test_settings_doc.py` holds the `accept_scope` row's list of what runs every landed command to the one list the
  merge job now uses (`gateprofile.EVERYTHING` together with `mergejob.ALSO`), after the two were joined; the row's
  words still match the code.
