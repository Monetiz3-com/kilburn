### Changed
- `tests/push.py` fetches main before anything else. A copy of the repository that had only its own branch skipped
  the change-note check without failing, and two edits of files only a release may edit reached the shared branch
  that way. `CHANGELOG.md` and `docs/LEARNINGS.md` are as on main again.
