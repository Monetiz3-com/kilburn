### Fixed
- The scan for what can put a project live now reads the settings that run a release (`production_cmd`, `staging_cmd`,
  `rollback_cmd`, `infra_apply_cmd`): one that is not empty is a sign by its key. Only what the kit generates in `.factory/`
  is left out (its own named files, and data files under its own folders); a script there is read, and a Makefile that
  calls one is followed. An approvals store inside the project hides only its own record files.
- The scan reads the candidates with two git processes in all, not one per file, keeps what it read for the tip it read so
  that the scan and the version of the owner's answer share it, resolves the origin's branch once for a command, and asks
  the remote nothing outside set-up, doctor, the look and a recorded "no". A fresh clone is dated by its own remote ref.
- A size setting of the wrong kind is the default and is said (`default:<name>`); the reasons of a disagreement name
  `must_stay`; `BUILD_NUMBER` alone no longer marks a shared computer.
