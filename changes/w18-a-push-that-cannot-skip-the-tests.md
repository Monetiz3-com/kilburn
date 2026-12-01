### Added
- `tests/push.py`: the push a contributor uses on a working branch. It merges the branch's head, runs the fast set on
  the merged tree and pushes only if that passed; when the branch moved meanwhile it merges again and checks that
  every file parses and that the lint and the change notes are clean. Three pushes in one hour had broken the shared
  branch (a line that did not parse, a line too long, an unmerged tree); a rule had not stopped them.
