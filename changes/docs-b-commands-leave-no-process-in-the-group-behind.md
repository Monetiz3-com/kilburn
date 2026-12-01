### Changed
- `docs/SETTINGS.md`: the rows of the commands the kit runs (now also `fast_check_cmd`) and the section about them say only
  what the code does: a local process the command leaves in its process group ends when it returns, and one that leaves the
  group (`setsid`, a daemon that detaches itself) does not. The `gates` row says every gate runs in the full run and
  before a release. `tests/test_settings_doc.py` holds the `setsid` case too.
