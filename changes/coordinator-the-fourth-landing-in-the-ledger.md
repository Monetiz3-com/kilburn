### Changed
- `docs/program/BUILD-LEDGER.md`: the fourth landing has its row: the frozen commit, what it held and how it was checked.
### Fixed
- The test that holds what a commit placed on a release commit is told needed a main that does not state the release
  yet, and took the real main for it: once the fourth landing was on main, the case could no longer be made and the
  test failed. It now makes its own older main in the throwaway repository (the real main without one folder's
  lines), so the case is made whatever main states. Tests only.
