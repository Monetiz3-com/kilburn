The owner's decision of 29 November 2026 is recorded here, because the change that made it (the milder stops of the git
guard) does not quote it.

### Changed
- The decision was given in answer to the coordinator's question whether two of the guard's stops may be made milder: a
  read of a git setting, and habit commands such as `git stash` or `git checkout -b`, refuse the one call instead of
  halting the team. The owner's words, as they stand: "yes to both...ill go with you and we sh9ud move forward".
- What it does not soften, and a test now holds through the real hook: taking away the hooks path (`git config --unset
  core.hooksPath`, `--unset-all`, `--remove-section core`, `--rename-section`, `--edit`) halts the team, because the
  hooks path is where the kit's own guard is wired in.
