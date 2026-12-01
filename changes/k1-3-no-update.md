### Changed
- The merge job no longer updates a branch that is behind main but merges cleanly (K1-3, FK-710). It grades the
  composed tree on main's tip and merges the approved head unchanged, so the job never voids an approval with its
  own push. In `merge_mode: job`, `setup` and `doctor` stop requiring up-to-date branches; `merge_mode: person`
  still requires them.

### Added
- A tree check after each merge: when main's new tree differs from the tree the job graded, the job writes
  `.factory/merge-halt`, health goes red (`merge_job_halted`) and nothing more merges until a person checks main
  and runs `factory merge-job --clear`.
