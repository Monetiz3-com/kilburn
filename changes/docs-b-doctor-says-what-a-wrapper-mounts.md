### Changed
- `docs/COMMANDS.md`, `doctor`: it also reads the project's shared git folder and says, in a `note` line with the command that
  clears it, when a replace ref, a hook the kit did not put there or a local git setting that can run a program is there; and
  when `FACTORY_GRADE_WRAPPER` is set it says whether the wrapper mounts `{work}` only (`ok`) or names the project, `.git` or
  no `{work}` (`note`).
- `docs/SETTINGS.md`, `FACTORY_GRADE_WRAPPER`: mount only the folder graded, never the project folder or its `.git`, because the
  graded tree's `.git` is only a pointer into the project's shared git folder.
- `tests/test_commands_doc.py` runs `reporting.gitfolder.notes` on a real repository (wrapper unset, good, and three bad ones;
  a hook; a git setting) and reads a real linked worktree's `.git`.
