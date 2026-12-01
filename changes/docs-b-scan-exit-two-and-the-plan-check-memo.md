### Changed
- `docs/COMMANDS.md`: `scan` exits `2` when nothing was found but not everything could be read (a link to nowhere, a file
  without permission), lists at most 200 files with a secret first, and refuses a path that does not exist.
  `tests/test_commands_doc.py` runs each case.
- `docs/ARCHITECTURE.md`: the plan check's last answer is kept in `.factory/work/plan-check.json`, per commit of main and
  settings, and a checkout a stopped pass left behind is swept at the next pass once an hour old. A test holds the file
  name, the folder prefix and the hour to `queue.plan_in_use_problems`.
- `tests/test_packs_doc.py`: a failing "not yet" check now names the sentence of PACKS.md to change.
