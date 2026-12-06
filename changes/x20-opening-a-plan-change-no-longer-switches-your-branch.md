### Fixed
- `factory plan open` made its commit by switching your branch to a temporary one, so a run that was stopped half way
  left you on that branch with your edit committed there, and the next run said "nothing to open". It now builds the
  commit without touching your branch, your index or your files, with no temporary branch, so a stop at any moment
  leaves nothing to clean up. Once the pull request is made, your edit is put away from the working folder as before.
