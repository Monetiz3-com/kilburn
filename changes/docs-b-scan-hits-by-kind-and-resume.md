### Changed
- `docs/COMMANDS.md`: `scan` with more than 20 files with hits prints a "hits by kind" line above the list, and a scan
  stopped with Ctrl-C and resumed with `--resume` ends with the same exit status and closing line as an unbroken one.
  `tests/test_commands_doc.py` runs both cases (20 and 21 files; a stopped and resumed scan against a whole one).
